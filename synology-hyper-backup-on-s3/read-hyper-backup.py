#!/usr/bin/env python3
"""Read a Synology Hyper Backup folder (.hbk) without a Synology.

Lists, tests or restores the files in a local, unencrypted .hbk folder.
It only reads the backup and never changes it. Needs Python 3.9 or later, nothing else.
See README.md for how it was tested and what it doesn't support.

  python read-hyper-backup.py <folder.hbk> list files.csv
  python read-hyper-backup.py <folder.hbk> test --count 50
  python read-hyper-backup.py <folder.hbk> restore <new folder> [--match TEXT] [--skip-duplicates]
"""
import argparse, csv, hashlib, os, random, re, sqlite3, stat, sys, zlib
from collections import OrderedDict

SHARD = 8 << 20          # every index file is 8 MiB, except the last one
MAGIC = 0x7053A86E
num = lambda b: int.from_bytes(b, 'big', signed=True)


def newest(folder, name):
    """Files end in a version number, such as 1.db.2. Return the highest one."""
    best = None
    for f in os.listdir(folder):
        m = re.fullmatch(re.escape(name) + r'(?:\.(\d+))?', f)
        if m and (best is None or int(m[1] or 0) > best[0]):
            best = (int(m[1] or 0), f)
    if best is None:
        raise FileNotFoundError(f'{name} not found in {folder}')
    return os.path.join(folder, best[1])


def lz4(src, size):
    """Unpack one raw LZ4 block."""
    out = bytearray(); i = 0; n = len(src)
    while i < n:
        token = src[i]; i += 1
        length = token >> 4
        if length == 15:
            while True:
                x = src[i]; i += 1; length += x
                if x != 255: break
        out += src[i:i + length]; i += length
        if i >= n: break
        offset = src[i] | src[i + 1] << 8; i += 2
        length = token & 15
        if length == 15:
            while True:
                x = src[i]; i += 1; length += x
                if x != 255: break
        length += 4
        if not 0 < offset <= len(out) or len(out) + length > size:
            raise ValueError('not an LZ4 block')
        start = len(out) - offset
        if offset >= length:
            out += out[start:start + length]
        else:
            piece = bytes(out[start:])
            out += (piece * (length // offset + 1))[:length]
    return bytes(out)


class Index:
    """A folder of numbered .idx files, read as one long file."""
    def __init__(self, folder):
        self.folder, self.open = folder, {}
        if num(self.read(0, 4)) != MAGIC:
            raise ValueError(f'unknown index format in {folder}')

    def read(self, offset, n):
        out = b''
        while n > 0:
            i, o = divmod(offset, SHARD)
            if i not in self.open:
                self.open[i] = open(newest(self.folder, f'{i}.idx'), 'rb')
            self.open[i].seek(o)
            data = self.open[i].read(min(n, SHARD - o))
            if not data: break
            out += data; offset += len(data); n -= len(data)
        return out


class Backup:
    def __init__(self, root):
        self.root = root
        with open(newest(root, '_Syno_TaskConfig'), encoding='utf-8', errors='replace') as f:
            if re.search(r'enable_data_encrypt="?true', f.read(), re.I):
                sys.exit('This backup is encrypted. This script cannot read it.')
        self.files = Index(os.path.join(root, 'Config', 'virtual_file.index'))
        self.chunks = Index(os.path.join(root, 'Pool', 'chunk_index'))
        if num(self.files.read(16, 4)) != 56 or num(self.chunks.read(16, 4)) != 29:
            sys.exit('This backup uses a layout that has not been tested. Stopping.')
        self.lists, self.buckets = {}, OrderedDict()

    def entries(self):
        """Every normal file in the newest version, as (path, position, size, modified)."""
        shares = os.path.join(self.root, 'Config', '@Share')
        for share in sorted(os.listdir(shares)):
            if share.startswith('@'): continue
            folder = os.path.join(shares, share)
            versions = [int(m[1]) for f in os.listdir(folder) if (m := re.match(r'(\d+)\.db', f))]
            path = os.path.abspath(newest(folder, f'{max(versions)}.db'))
            db = sqlite3.connect('file:' + path.replace('\\', '/').replace('?', '%3f') + '?mode=ro&immutable=1', uri=True)
            db.text_factory = lambda b: b.decode('utf-8', 'replace')
            rows = {r[0]: r for r in db.execute(
                'SELECT name_id_v2, pname_id_v2, file_name, off_virtual_file, size, mtime_sec, mode FROM version_list')}
            db.close()
            for r in rows.values():
                if not stat.S_ISREG(r[6]) or '@Syno' in r[2]: continue
                parts, parent = [r[2]], r[1]
                while parent in rows and len(parts) < 100:
                    parts.append(rows[parent][2]); parent = rows[parent][1]
                yield '/'.join([share] + parts[::-1]), r[3], r[4], r[5]

    def bucket(self, number):
        if number in self.buckets:
            self.buckets.move_to_end(number)
        else:
            folder = os.path.join(self.root, 'Pool', '0', str(number >> 11))
            with open(newest(folder, f'{number & 2047}.index'), 'rb') as f: index = f.read()
            if num(index[:4]) != MAGIC or num(index[16:20]) != 32:
                raise ValueError(f'unknown layout in bucket {number}')
            self.buckets[number] = index, open(newest(folder, f'{number & 2047}.bucket'), 'rb')
            if len(self.buckets) > 32: self.buckets.popitem(last=False)[1][1].close()
        return self.buckets[number]

    def read(self, position, size):
        """Yield the file piece by piece. Raises an error if any checksum is wrong."""
        if size == 0: return
        if position < 0: raise ValueError('stored in Pool/file_pool, which is not supported')
        pointer = num(self.files.read(position, 8))
        number, offset, done = pointer >> 48, pointer & 0xFFFFFFFFFFFF, 0
        if number not in self.lists:
            self.lists[number] = Index(os.path.join(self.root, 'Config', f'file_chunk{number}.index'))
        while done < size:
            key = num(self.lists[number].read(offset, 8)); offset += 8
            for _ in range(17):                 # a record can point to another record
                record = self.chunks.read(key, 29)
                if not record[0] & 1: break
                key = num(record[1:9])
            index, data = self.bucket(num(record[1:5]))
            at = num(record[5:9]); r = index[at:at + 32]
            if len(r) < 32 or zlib.crc32(r[:28]) != int.from_bytes(r[28:], 'big'):
                raise ValueError('damaged bucket index')
            packed, start, full = num(r[:4]), num(r[4:8]), num(r[8:12])
            data.seek(start); raw = data.read(packed)
            for unpack in (lambda: lz4(raw, full), lambda: raw, lambda: zlib.decompress(raw)):
                try: piece = unpack()
                except (ValueError, IndexError, zlib.error): continue
                if hashlib.md5(piece).digest() == r[12:28]: break
            else:
                raise ValueError('checksum does not match')
            done += len(piece)
            yield piece
        if done != size: raise ValueError(f'expected {size} bytes, got {done}')


def safe(path):
    """Windows can't use some characters, or names ending in a space or dot."""
    return '/'.join((re.sub(r'[<>:"\\|?*\x00-\x1f]', '_', p).rstrip(' .') or '_') if os.name == 'nt'
                    else ('_' if p in ('', '.', '..') else p) for p in path.split('/'))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('backup'); sub = a.add_subparsers(dest='do', required=True)
    sub.add_parser('list').add_argument('csv')
    t = sub.add_parser('test'); t.add_argument('--count', type=int, default=50); t.add_argument('--match', default='')
    r = sub.add_parser('restore'); r.add_argument('to'); r.add_argument('--match', default='')
    r.add_argument('--skip-duplicates', action='store_true', help='keep one copy of files with the same contents')
    o = a.parse_args()
    b = Backup(o.backup)
    files = [f for f in b.entries() if getattr(o, 'match', '').lower() in f[0].lower()]
    print(f'{len(files):,} files, {sum(f[2] for f in files):,} bytes')
    if o.do == 'list':
        with open(o.csv, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f); w.writerow(['Path', 'Bytes', 'Modified (Unix time)'])
            w.writerows((p, s, m) for p, _, s, m in sorted(files))
        return 0
    if o.do == 'test' and len(files) > o.count: files = random.sample(files, o.count)
    good = same = 0; bad = []; seen = {}; sums = None
    if o.do == 'restore':
        os.makedirs(o.to, exist_ok=True)
        if os.listdir(o.to): sys.exit('The restore folder must be empty.')
        sums = open(os.path.join(o.to, 'SHA256SUMS'), 'w', encoding='utf-8', newline='\n')
    for path, position, size, modified in files:
        part = None
        try:
            sha = hashlib.sha256()
            if sums:
                name = safe(path); target = os.path.join(o.to, *name.split('/'))
                if os.path.exists(target): raise ValueError('another file already has this name')
                os.makedirs(os.path.dirname(target), exist_ok=True)
                part = target + '.part'
                with open(part, 'wb') as f:
                    for piece in b.read(position, size): f.write(piece); sha.update(piece)
                if o.skip_duplicates and size and sha.digest() in seen:
                    os.remove(part); same += 1; continue
                os.replace(part, target); os.utime(target, (modified, modified))
                seen[sha.digest()] = name; sums.write(f'{sha.hexdigest()}  {name}\n')
            else:
                for piece in b.read(position, size): pass
            good += 1
        except Exception as e:
            if part and os.path.exists(part): os.remove(part)
            bad.append(path); print(f'FAILED  {path}: {e}')
    if sums: sums.close()
    print(f'{good:,} OK, {same:,} duplicates skipped, {len(bad):,} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
