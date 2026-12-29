# Copy iCloud Drive to Dropbox with rclone

Copies one iCloud Drive folder to Dropbox from a Windows PC. rclone signs in to both services, so files pass through the PC without being saved on it. The script only copies and checks. It never deletes anything.

**Two scripts do this.** For anything important, use [Copy-ICloudToDropbox.ps1](https://eilesystems.github.io/toolbox/) from the toolbox. It has a menu, lets you pick the folder by number, and compares file contents. The script in this folder is simpler and compares sizes only, unless you use `-Mode FullCheck`.

| Status, 24 December 2026 | |
|---|---|
| Toolbox script, full check | **Worked on real accounts** on a Windows VM: 27,231 files verified ([results](#results-of-the-first-real-migration)) |
| Toolbox script, repairing damaged files | Tested on stand-in folders only. The real run found nothing to repair |
| Script in this folder | Tested on stand-in folders only |

**Checking a copy, any copy?** Go to [How to check things](#how-to-check-things).

Related: [making an Azure VM for the copy](https://github.com/tiramochi/test-lab) and [opening an old Synology backup on S3](../synology-hyper-backup-on-s3/README.md).

## Before you start

- [ ] Windows PowerShell 5.1 or PowerShell 7
- [ ] rclone 1.69 or later, the first version with iCloud Drive support. The script installs it with winget if it's missing, but doesn't update an older version
- [ ] Your Apple Account email, password and a trusted device for the 2FA code. App-specific passwords don't work
- [ ] On the iPhone, **Settings > your name > iCloud > Access iCloud Data on the Web** turned on
- [ ] Enough free space in Dropbox for the whole folder
- [ ] PC plugged in, with sleep turned off until the copy finishes

**Warning:** rclone saves your Apple password and both sign-ins in `rclone.conf`. The password is only obscured, not encrypted. Never copy that file into this repo. [Step 7](#7-remove-the-icloud-sign-in) removes the iCloud sign-in afterwards.

**Note:** rclone rates its iCloud Drive support as Tier 4 (experimental). Test with one small folder first.

## Steps

### 1. Install rclone

The script installs rclone with winget if it's missing. You need rclone for steps 2 and 3 before the script can copy anything, so either run the script once now (it stops at `Remote 'icloud:' is not set up`, which is fine) or install it yourself:

```powershell
winget install --id Rclone.Rclone -e
```

Open a new PowerShell window, then check it:

```powershell
rclone version
```

**Expected:** `rclone v1.69` or later.

### 2. Connect iCloud Drive

```powershell
rclone config
```

| Prompt | Answer |
|---|---|
| New remote | `n` |
| name | `icloud` |
| Storage | `iclouddrive` |
| service | Press Enter (`drive`) |
| apple_id | Your Apple Account email |
| password | `y`, then your normal Apple password twice |
| Edit advanced config | `n` |
| config_2fa | The code from your trusted device, or `sms` for a text |
| Keep this remote | `y` |

Check it:

```powershell
rclone lsd icloud:
```

**Expected:** a list of your top-level iCloud Drive folders.

### 3. Connect Dropbox

Run `rclone config` again.

| Prompt | Answer |
|---|---|
| New remote | `n` |
| name | `dropbox` |
| Storage | `dropbox` |
| client_id and client_secret | Press Enter for both |
| Edit advanced config | `n` |
| Use web browser to authenticate | `y`, then approve in the browser |
| Keep this remote | `y` |

Check the connection and the free space:

```powershell
rclone about dropbox:
```

### 4. Preview

Open [copy-icloud-to-dropbox.ps1](copy-icloud-to-dropbox.ps1) and set your folders on these lines:

```powershell
[string]$Source = 'icloud:Videos',
[string]$Destination = 'dropbox:Videos',
```

Then, in the script's folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\copy-icloud-to-dropbox.ps1
```

**Expected:** the file count and total size, a `Skipped copy as --dry-run is set` line for each file, then `OK: preview only, nothing was copied.`

### 5. Copy

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\copy-icloud-to-dropbox.ps1 -Mode Copy
```

**Expected:** `OK: copy finished.`

If it stops, run the same command again. Finished files are skipped. A file that was only partly copied starts again from the beginning.

### 6. Check

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\copy-icloud-to-dropbox.ps1 -Mode Check
```

**Expected:** `OK: every file is in the destination with the same size.`

- Use the same `-VideosOnly` setting as the copy. Otherwise skipped files are reported as missing.
- iCloud Drive gives rclone no checksums, so this compares names and sizes only.
- `-Mode FullCheck` compares the contents. It downloads every file from **both** services, so it uses about twice the folder's size in data.
- Play a few files in the Dropbox app as well, including the longest one.

**Warning:** don't delete anything from iCloud Drive until the check says OK and you have a second copy somewhere else, such as an external drive.

### 7. Remove the iCloud sign-in

When you no longer need it:

```powershell
rclone config delete icloud
```

This removes the saved sign-in from the PC. It doesn't touch any files.

## Options

| Option | rclone flag | Turn it on when |
|---|---|---|
| `-BwLimit '4M'` | `--bwlimit` | The copy makes your internet too slow. `4M` is 4 MiB per second |
| `-BwLimit '08:00,1M 23:00,off'` | `--bwlimit` | You want slow by day and full speed from 23:00 |
| `-VideosOnly` | `--include` | The folder has other files you don't want to copy |
| `-SkipExisting` | `--ignore-existing` | Dropbox must never be overwritten. Later changes to a file are then not copied |
| `-Transfers 4` | `--transfers` | Your connection is fast. The default is 2 |

Example:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\copy-icloud-to-dropbox.ps1 -Mode Copy -VideosOnly -BwLimit '08:00,1M 23:00,off'
```

Always on: 5 retries with a 30-second wait, and 20 low-level retries for a weak connection.

**Not used on purpose:** `rclone sync` and `rclone move`. Sync deletes files in Dropbox that aren't in iCloud Drive, and move deletes the iCloud originals.

## How to check things

Useful in any migration, not only this one. Every command here only reads.

| Question | Section |
|---|---|
| How many files are there, and how big? | [Count files](#count-files-and-size) |
| Which folders take up the most space? | [Folder sizes](#folder-sizes) |
| Which files are the biggest? | [Biggest files](#biggest-files) |
| Why don't two counts agree? | [Counts that differ](#counts-that-differ) |
| Is anything missing or corrupted? | [Compare both sides](#compare-both-sides) |
| Which files are missing or different? | [List the problem files](#list-the-problem-files) |
| What did it copy? | [See what was copied](#see-what-was-copied) |
| How fast is it, and when will it finish? | [Speed and time left](#speed-and-time-left) |
| Will it fit? | [Free space](#free-space) |
| Why does rclone say the folder isn't found? | [Find the exact path](#find-the-exact-path) |
| Can I delete the original now? | [Before you delete the source](#before-you-delete-the-source) |

Set these first, in the same PowerShell window. `.Normalize()` matters for Japanese and accented names ([why](#find-the-exact-path)):

```powershell
$src  = 'icloud:Documents/Videos'.Normalize()
$dst  = 'dropbox:Videos'.Normalize()
$logs = "$env:LOCALAPPDATA\rclone-logs"
$skip = '--ignore-case', '--exclude', '.DS_Store', '--exclude', 'Thumbs.db', '--exclude', 'desktop.ini'
```

### Count files and size

```powershell
rclone size $src --checkers 16 @skip
rclone size $dst --checkers 16 @skip
```

**Expected:** the same **Total objects** and the same number of bytes on both sides. Compare the exact numbers in brackets, not the rounded ones.

- It counts files, not folders.
- It lists everything again each time, so the count is always current. It never opens a file, so it's much faster than a full check.
- Matching counts don't prove that the contents match. For that, [compare both sides](#compare-both-sides).

### Folder sizes

Shows what fills up a whole remote, biggest first. Use it to free up space, or to decide what to move.

**Browse it:**

```powershell
rclone ncdu icloud: --dry-run
```

- Arrow keys open a folder and go back. `Q` quits. Files are listed too, biggest first.
- **Slow is normal.** rclone asks about every folder one by one, so many small folders take the longest. Add `--checkers 16`, or point it at one folder.
- **Keep `--dry-run`.** `D` deletes the selected folder in this tool, and `--dry-run` makes it only pretend to.
- `Waiting for root...` means it's waiting for the first list of folders. If it lasts more than a minute or two, quit and run `rclone lsd icloud: -v` to see the error.
- Sizes keep growing while it counts. Wait until they stop changing.

**Save a report:** shows the 30 biggest folders and saves the full list as `folder-sizes.csv` in your user folder. It only reads.

```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$remote = 'icloud:'    # or 'dropbox:', or one folder such as 'icloud:Documents'
$depth  = 2            # how many folder levels to show

$sum = @{}
rclone lsf $remote -R --files-only --format sp --checkers 16 | ForEach-Object {
    $size, $path = $_ -split ';', 2
    $parts = $path -split '/'
    $n = [Math]::Min($depth, $parts.Count - 1)
    $key = if ($n) { $parts[0..($n - 1)] -join '/' } else { '(top level)' }
    if (-not $sum[$key]) { $sum[$key] = @{ Files = 0; Bytes = 0 } }
    $sum[$key].Files++
    $sum[$key].Bytes += [long]$size
}
if ($LASTEXITCODE -ne 0) { Write-Host 'rclone reported an error, so this report may be incomplete.' -ForegroundColor Red }
$report = $sum.GetEnumerator() | Sort-Object { $_.Value.Bytes } -Descending | ForEach-Object {
    [pscustomobject]@{ GB = [Math]::Round($_.Value.Bytes / 1e9, 2); Files = $_.Value.Files; Folder = $_.Key }
}
$report | Select-Object -First 30 | Format-Table -AutoSize
$report | Export-Csv "$HOME\folder-sizes.csv" -NoTypeInformation -Encoding UTF8
```

- It can take several minutes with nothing on screen.
- GB here means 1,000,000,000 bytes, the same as on a Mac.
- `icloud:` covers iCloud Drive only. Photos, device backups and Messages also use iCloud storage. See them on the iPhone under **Settings > your name > iCloud > Storage**.
- Deleting? Go through [Before you delete the source](#before-you-delete-the-source) first.
- The report was tested on stand-in folders only, not yet on real iCloud.

### Biggest files

Lists the 50 biggest files. It only reads, and shows nothing until it has gone through everything:

```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8
rclone lsf icloud: -R --files-only --format sp --checkers 16 |
    Sort-Object { [long]($_ -split ';')[0] } -Descending | Select-Object -First 50 |
    ForEach-Object { $s, $p = $_ -split ';', 2; '{0,8:N2} GB  {1}' -f ($s / 1e9), $p }
```

Tested on stand-in folders only.

### Counts that differ

| Difference | Usual reason |
|---|---|
| Mac says 760 GB, Dropbox says 708 GB | Same size. Mac counts 1 GB as 1,000,000,000 bytes, Dropbox as 1,073,741,824. Compare bytes |
| Finder shows more items than rclone | Finder counts folders too |
| One side has a few more files | Hidden helper files, such as `.DS_Store`, which Dropbox refuses |
| The check matched fewer files than the count | Helper files, or two files with the same name in one folder |

**Count again with helper files included:**

```powershell
rclone size $src --checkers 16
```

**List the helper files with their sizes:**

```powershell
rclone lsf $src -R --files-only --format sp --ignore-case --include .DS_Store --include Thumbs.db --include desktop.ini
```

**Look for files that were ignored because of a duplicate name:**

```powershell
Select-String "$logs\*.log" -Pattern 'Duplicate'
```

**Expected:** nothing. If it prints a file, that file was **not** checked. Don't delete the source.

### Compare both sides

| Problem | Quick check (names and sizes) | Full check (contents) |
|---|---|---|
| Missing file | Finds it | Finds it |
| Half-copied file | Finds it | Finds it |
| Damaged file with the right size | **Misses it** | Finds it |

**Quick check:**

```powershell
rclone check $src $dst --one-way --size-only @skip
```

**Expected:** `0 differences found`, and a number of matching files equal to your count. Ignore `No common hash found`: this check only uses sizes.

**Full check:** run the toolbox script and choose **4**. Choosing **2. Copy** does it too, before and after copying.

| It says | Meaning |
|---|---|
| `VERIFIED` | Every file it checked has the same contents. This is the one to trust |
| `OK` | Names and sizes match. Contents weren't compared |
| `NOT OK` | Something is missing, different or unreadable. Don't delete anything |

- **How it works:** Dropbox keeps a fingerprint of every file. rclone reads the file from iCloud Drive, works out the same fingerprint, and compares. Nothing is downloaded from Dropbox.
- **Stopping is fine.** Fingerprints are remembered on that PC, so the next run reads only what's left. A new PC or VM starts from zero.
- **Match the numbers.** The matching files should equal the count without helper files.
- rclone marks the feature behind this (`hasher`) as experimental.

**Other services:** plain `rclone check $src $dst --one-way` already compares contents if both sides keep the same type of fingerprint. If it says `No common hash found` or `hashes could not be checked`, the contents are **not** proven, even when it also says `0 differences`. Add `--download` to compare them by reading both sides in full.

### List the problem files

The toolbox script saves these lists for every check in the log folder:

| File | Contents |
|---|---|
| `check-<date>-missing.txt` | Not in Dropbox |
| `check-<date>-different.txt` | In Dropbox, but doesn't match |
| `check-<date>-unreadable.txt` | Couldn't be read |
| `check-<date>-same.txt` | Matches |

```powershell
Get-ChildItem $logs -Filter 'check-*.txt' | Select-Object Name, Length
```

**Expected:** the newest missing, different and unreadable files are empty (`Length` 0) or not there at all.

### See what was copied

```powershell
$c = Select-String "$logs\*.log" -Pattern ': Copied \('
"Copied: $($c.Count)"
$c | ForEach-Object { $_.Line }
```

| In the log | Meaning |
|---|---|
| `Copied (new)` | It wasn't there yet |
| `Copied (replaced existing)` | It was there but didn't match |
| `Copied: 0` | Nothing needed copying, or only a check was run |

- Only copies made on this PC are listed.
- Times use the PC's own clock. An Azure VM can be 17 hours behind Japan, so today's lines may show yesterday's date.

### Speed and time left

A full check shows no MB/s, and its percentage only covers the files queued so far, so ignore `99%`. Take two readings of **Checks** and **Elapsed time** a few minutes apart:

```powershell
$total = 27232                                   # files, from the count
$n1 = 847;   $t1 = [timespan]'00:04:21'          # first reading
$n2 = 4922;  $t2 = [timespan]'00:24:53'          # second reading

$rate = ($n2 - $n1) / ($t2 - $t1).TotalSeconds
'{0:N1} files a second, about {1:N0} minutes left' -f $rate, (($total - $n2) / $rate / 60)
```

- **Real speed:** Task Manager > Performance > Ethernet. It's in Mbps, so divide by 8 for MB/s.
- Files a second goes up and down with file size, so don't work out MB/s from it until the run is nearly done.
- **Listed** counts files and folders on both sides together. When it stops rising, rclone has found everything.

| Step | Receive | Send |
|---|---|---|
| Full check | High | Low |
| Copy | High | High |

If **Receive** stays near zero and **Checks** stops moving for several minutes, the service may be slowing you down.

### Free space

```powershell
rclone about dropbox:
```

Compare **Free** with the total size of the source.

### Find the exact path

`directory not found` has three usual causes:

1. **The folder was moved, renamed or deleted.** Check this first.
2. **The path is slightly wrong.** Go down one level at a time:

   ```powershell
   rclone lsd icloud:
   rclone lsd icloud:Documents
   ```

3. **The letters are stored differently.** Macs save some letters, such as ボ or é, in two parts. They look identical but don't match. `.Normalize()` fixes it. The toolbox script does this for you.

### Before you delete the source

- [ ] The full check said `VERIFIED`, not just `OK`
- [ ] The number of matching files equals the source count without helper files
- [ ] Any difference in the counts is explained
- [ ] You played a few files from the new place, including the largest
- [ ] There's a **second copy** somewhere else, such as an external drive
- [ ] The logs are saved, if you want to keep a record

Then delete the source, and leave its trash alone for a while. iCloud normally keeps deleted files in **Recently Deleted** for 30 days.

Clean up last: remove the sign-ins (`rclone config delete icloud`), then delete the VM's whole **resource group**. Deleting only the VM can leave a disk and an IP address that still cost money.

## How many files at once

Test it, because the VM's specs don't decide it. Checked December 2026.

| | Value |
|---|---|
| VM in the [test-lab](https://github.com/tiramochi/test-lab) repo | `Standard_B4ps_v2`, Japan East |
| CPU and memory | 4 CPUs, 16 GiB |
| Network limit | 6,250 Mbps, about 745 MiB/s |
| Measured with 2 files at once | About 33 MiB/s, one reading 32 seconds into a copy |

The VM was using under 5% of its network. The likely limits are iCloud Drive and Dropbox, and neither was found to publish a speed limit.

**For checking,** the toolbox script reads 8 files at once, and that's fixed. It averaged about 125 MB/s over the whole folder, with no sign of being slowed down. rclone sets no maximum. 16 or 32 might be faster but is untested on iCloud, and Apple does slow down accounts that ask for too much.

| Files at once | Use for |
|---|---|
| 4 | Slow connection |
| 8 | Good starting point (untested guess) |
| 16 | Fast network, such as a cloud VM (untested guess) |

### Find the best number

These are real copies, so nothing is wasted. Set the first two lines to your folders, and use the same Dropbox folder every time:

```powershell
$src = 'icloud:Videos'
$dst = 'dropbox:Videos'
foreach ($n in 4, 8, 16) {
    Write-Host "`n=== $n files at once ===" -ForegroundColor Cyan
    rclone copy $src $dst --transfers $n --checkers 16 --max-duration 3m --cutoff-mode soft --stats 30s --stats-one-line --stats-log-level NOTICE --ignore-case --exclude .DS_Store --exclude desktop.ini --exclude Thumbs.db
}
```

- Each round starts new files for 3 minutes, then finishes the ones it's on. `max transfer duration reached` is expected.
- Compare the last `MiB/s` of each round. File sizes vary, so only a clear gap counts: pick 16 if it's at least 20% faster than 8.
- `too_many_requests` means Dropbox is slowing you down. Go lower.

### Running it on the test lab VM

- **Cost:** sending data out of Azure is free for the first 100 GB a month, then $0.12 per GB from Asia. 708 GiB is about $73. Data coming in is free, so checking costs almost nothing. On a student subscription this uses up credit, and Azure disables the subscription when the credit runs out.
- **Deadline:** the VM shuts down at 18:30 JST and is deleted at 19:00 JST. Finished files are safe in Dropbox, but you have to sign in to both services again on a new VM.
- Disconnecting from Remote Desktop is fine. Signing out stops the copy.

## Start again from a clean Dropbox folder

You rarely need this. Files that were only partly copied never show up in Dropbox, and finished ones are skipped.

**Easiest:** use [Copy-ICloudToDropbox.ps1](https://eilesystems.github.io/toolbox/) from the toolbox and choose **6. Clear Dropbox folder**. It can only delete the Dropbox folder you picked. It refuses to clear the whole Dropbox, checks that the connection really is Dropbox, and asks you to type `DELETE`.

**By hand:** preview first, then delete.

```powershell
rclone purge "dropbox:Videos" --dry-run
rclone purge "dropbox:Videos"
```

**Warning:** check that it says `dropbox:` and has a folder name after the colon. The same command with `icloud:` would delete your originals, and `dropbox:` alone means your whole Dropbox.

Deleted by mistake? Restore it on dropbox.com under **Deleted files**, for 30 days on Basic and Plus or 180 days on Standard.

## iCloud limits

Researched December 2026.

- **Apple publishes no limit** that we could find for how many files can be read at once, or how much per day.
- **Apple does slow accounts down.** In [this developer thread](https://developer.apple.com/forums/thread/770908) the server answered 503 and asked for a wait of about 20 seconds. In [this report](https://github.com/icloud-photos-downloader/icloud_photos_downloader/issues/1557) the block followed the account to other machines and networks, so a new VM may not help.
- **rclone sets no maximum** for `--checkers`. The default is 8. It starts at most about 100 iCloud requests a second and tries a refused one up to 10 times.
- **Suggested, untested on iCloud:** 8 is safe, then try 16. Go to 32 only if 16 was clearly faster with no errors.
- A file that fails is never counted as `VERIFIED`. Run the check again.

## Results of the first real migration

24 December 2026, on an Azure VM running Windows.

| | |
|---|---|
| Source | 27,232 files, 760,621,290,235 bytes (760.62 GB, or 708.38 GiB) |
| Skipped on purpose | 1 helper file, 59,396 bytes |
| Verified | **27,231 files with the same contents** |
| Missing, different or unreadable | 0 |
| Copied during this run | 0. Earlier runs had already uploaded everything |
| Time for the full check | About 1 hour 40 minutes, 8 files at once |

## What we learned

1. **"Finished" isn't proof.** A normal copy compares size and date. In testing, a damaged file with the right size was skipped by the copy and passed the quick check. Only comparing contents found it.
2. **Copying again doesn't repair a damaged file.** It has to be uploaded again on purpose with `--ignore-times`. The toolbox script does that.
3. **`0 differences` can hide files that were never compared.** Look for `could not be checked` as well.
4. **Count before, count after, and explain every difference.** One missing file out of 27,232 was worth chasing. It was a `.DS_Store`.
5. **Write down the exact source count and bytes at the start.** It settled every question later on.
6. **Stopping is safe.** Dropbox never shows a half-copied file, and finished files are skipped, as long as you choose the same two folders.
7. **Work out the cloud cost first.** Sending data out of Azure costs money and receiving is free. The first free credit ran out during the upload.
8. **Check on the same VM you copied from, if you can.** It remembers fingerprints. A new VM has to read everything again.
9. **Don't delete the source until the last question is answered.** The folder was deleted early and had to come back from Recently Deleted to finish the count.

## Changing the toolbox script

The script prints its version at the start, and the page shows the same one. For each change to `Copy-ICloudToDropbox.ps1` in the `toolbox` repo:

1. Set `$version = 'unstamped'` and commit the change.
2. Replace it with that commit's short ID and the date. Update the commit link, date and size in `index.html`.
3. Commit and push again.

Raw GitHub links can show the old file for about 5 minutes. A link with the commit ID in it is always right.

Keep it working in Windows PowerShell 5.1 and 7: plain ASCII text, Windows line endings, and everything inside `& { }` so that `irm ... | iex` works. The only delete command is the one that clears the Dropbox folder. Nothing may ever write to iCloud.

**Possible next step:** let the check ask for 4, 8, 16 or 32 files at once. It's fixed at 8 now.

## Still to do

As of 24 December 2026:

- [ ] Copy the folder to an external drive, before deleting it from iCloud
- [ ] Play a few videos from Dropbox, including the largest
- [ ] Remove the iCloud sign-in from the VM, then delete its resource group
- [ ] Delete the folder from iCloud
- [ ] Set up the [test lab with GitHub buttons](https://github.com/tiramochi/test-lab)

## Logs

Logs are saved in `%LOCALAPPDATA%\rclone-logs`. They list file names, so delete them when you're done if the names are private. Logs on a VM disappear with the VM, so copy the folder first if you want a record.

## Troubleshooting

### System files are refused

- **Symptom:** `file name ".DS_Store" is disallowed - not uploading`, and the check says NOT OK.
- **Cause:** Dropbox doesn't accept `.DS_Store`, `desktop.ini` or `Thumbs.db`.
- **Fix:** Ignore it if those are the only errors. The toolbox script skips these files.

### iCloud sign-in expired

- **Symptom:** `Could not read icloud:...` after it worked before.
- **Cause:** Apple's sign-in for rclone lasts 30 days.
- **Fix:** Run `rclone config reconnect icloud:`, enter a new 2FA code, then run the copy again.

### Missing PCS cookies

- **Symptom:** `Missing PCS cookies from the request` or a `requestPCS:` error.
- **Cause:** Web access to iCloud is off, or Apple is waiting for approval. This is common with Advanced Data Protection on.
- **Fix:** Turn on **Access iCloud Data on the Web**, approve the prompt on your trusted device, then run `rclone config reconnect icloud:`.

### Dropbox browser sign-in doesn't finish

- **Cause:** A firewall is blocking `http://127.0.0.1:53682/`, which rclone uses during sign-in.
- **Fix:** Allow it, then run `rclone config` again.

## References

- [rclone: check](https://rclone.org/commands/rclone_check/)
- [rclone: hasher](https://rclone.org/hasher/)
- [rclone: iCloud Drive](https://rclone.org/iclouddrive/)
- [rclone: Dropbox](https://rclone.org/dropbox/)
- [rclone: global flags](https://rclone.org/flags/)
- [Azure: Bpsv2 VM sizes](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/general-purpose/bpsv2-series)
- [Azure: bandwidth pricing](https://azure.microsoft.com/en-us/pricing/details/bandwidth/)
