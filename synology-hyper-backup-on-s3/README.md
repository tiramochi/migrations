# Get photos out of a Synology Hyper Backup on Amazon S3, without a Synology

An old Synology backed up its photos to an S3 bucket in 2021. The Synology is gone, and the backup can't be viewed as photos. This is how to find out what's in it, open it, and move it somewhere easy to view, for about $1 to $2.

| Status, 29 December 2026 | |
|---|---|
| Checking the bucket | **Done** on the real backup |
| Opening the backup without a Synology | **Works.** 31 real photos and videos rebuilt, every checksum matched |
| [read-hyper-backup.py](read-hyper-backup.py) | Tested on real pieces of the backup, not yet on a whole one ([details](#the-script)) |
| Restoring everything and moving it | **Not started** |
| New home for the photos | Amazon Photos, straight from AWS ([routes](#straight-from-aws)) |

Related: [copy to Dropbox and check it](../icloud-to-dropbox/README.md).

## What was in the bucket

| | |
|---|---|
| Made by | Hyper Backup, one version, 11 December 2021, marked complete |
| Encrypted | No |
| In S3 | 2,760 objects, 70,894,298,806 bytes (70.9 GB) |
| Unpacked | 28,257 files, 90,970,320,891 bytes (91.0 GB) |
| Duplicates | About 10,400 files with the same name and size, 18.5 GB |
| Without duplicates | About 72 GB: 47 GB of photos and 495 videos (24.9 GB) |
| Region and storage class | US West (N. California). 99% Standard-IA, the rest Standard. No Glacier |

## Check a bucket before downloading anything

Run these in **CloudShell** in the AWS console. They only read, and cost next to nothing:

```bash
B=<bucket name>
aws s3api get-bucket-location --bucket $B     # null means us-east-1
aws s3 ls s3://$B/
aws s3api list-objects-v2 --bucket $B --query "Contents[].[StorageClass,Size]" --output text |
  awk '{s[$1]+=$2;n[$1]++} END{for(c in s) printf "%s: %.1f GB, %d objects\n",c,s[c]/1e9,n[c]}'
```

| What you see | What it is |
|---|---|
| A `.hbk` folder with `Config`, `Control`, `Guard` and `Pool` | Hyper Backup. Needs unpacking |
| Normal folders and files | Probably Cloud Sync. Open them as they are |
| Nothing in S3, but vaults in **S3 Glacier** | Probably the Glacier Backup package |

The small file `_Syno_TaskConfig` inside the `.hbk` folder says which folders were backed up and whether it's encrypted (`enable_data_encrypt`).

## What it costs to get data out of AWS

Checked December 2026. There are two charges: internet transfer, and retrieval for the colder storage classes.

| Internet transfer | Cost |
|---|---|
| First 100 GB a month, whole account | Free |
| After that | $0.09 per GB from US and EU regions. More from Tokyo |
| Through CloudFront, pay-as-you-go | First 1 TB a month free. Takes some setup |
| Moving everything out of S3 or AWS | Ask AWS Support **before** you start. They can waive it |

| Storage class (US prices) | Retrieval per GB | Restore first? |
|---|---|---|
| Standard | Free | No |
| Standard-IA, One Zone-IA | $0.01 | No |
| Glacier Instant | $0.03 | No |
| Glacier Flexible | Bulk is free | Yes, hours |
| Deep Archive | Bulk is $0.0025 | Yes, up to about 2 days |

**For this backup:** about $0.65 for retrieval and $0 for transfer, if it's downloaded once in a month. Keeping it costs about $1 a month.

The bucket's region sets the price, not where you are.

## Ways to open the backup

| Tool | Good | Not so good |
|---|---|---|
| Hyper Backup Explorer (Synology, free) | Windows, Mac and Linux. No NAS needed | Can't read S3, so the whole `.hbk` folder must be downloaded first. **It failed here once before, reason unknown** |
| [hbkit](https://pypi.org/project/hbkit/) (open source) | Can read a bucket mounted with rclone | Beta. Not tested here |
| [read-hyper-backup.py](read-hyper-backup.py) | One file, only needs Python. Checks every piece | Local folder only. No encryption |

If Explorer won't open it, check that the whole `.hbk` folder is there, including empty files, and that nothing was renamed. Then open `SynologyHyperBackup.bkpi`, which is an empty file on purpose.

## The script

```bash
python read-hyper-backup.py <folder.hbk> list files.csv
python read-hyper-backup.py <folder.hbk> test --count 50
python read-hyper-backup.py <folder.hbk> restore <new empty folder> --skip-duplicates
```

- **It never changes the backup.** Every piece is checked against the backup's own checksums, and a file that fails is not saved.
- **`restore`** keeps folders and dates, and writes `SHA256SUMS`, a fingerprint of every file, for checking later copies.
- **`--skip-duplicates`** compares contents, not names. It keeps only the first copy, so some folders end up with fewer files.

| Tested | Result |
|---|---|
| List all files from the real index | 28,257 files |
| Restore 5 real photos | Same as the originals |
| One damaged piece | Refused, nothing saved |
| Backup marked as encrypted | Stops with a message |

**Not tested:** a full restore, backups with several versions, `--skip-duplicates` finding a real duplicate, Windows, and files stored in `Pool/file_pool` (it reports those as failed). Unpacking is plain Python, so expect it to be slow.

### How the format works

All numbers are big-endian. Most files end in a version number (`1.db.2`). Use the highest.

1. `Config/@Share/<share>/<version>.db` is a SQLite list of files. `off_virtual_file` points into step 2.
2. `Config/virtual_file.index` (56-byte records) starts with 8 bytes: the top 16 bits are a number N, the rest is an offset.
3. `Config/file_chunk<N>.index` at that offset is a list of 8-byte keys, one for each piece of the file.
4. `Pool/chunk_index` (29-byte records) turns a key into a bucket number and an offset. If the lowest bit of the first byte is 1, it points to another record instead.
5. `Pool/0/<bucket / 2048>/<bucket % 2048>.index` (32-byte records) gives the packed size, offset, full size, MD5 and CRC32.
6. The `.bucket` file with the same name holds the data, packed with LZ4.

The `.idx` files are one long file cut every 8 MiB. Two of their headers claimed slightly more data than was there. It didn't matter: the last files in the backup were still complete.

## Where to put the photos

It had to be cheap, easy to view on a phone, all in one place, and work from the command line with proper checking. Google Photos and iCloud weren't options here.

Prices are for Japan, December 2026, unless marked.

| Option | Cost | Command line | Main drawback |
|---|---|---|---|
| Dropbox | Depends on the plan | **rclone, with content checks** | More of a file app than a photo app. Already used for something else here |
| Amazon Photos, 100 GB | ¥2,490 a year | **No official way** | Loses folders. No way to verify the upload |
| Amazon Photos with Prime | ¥5,900 a year | **No official way** | Unlimited photos, but only 5 GB of video |
| OneDrive, 100 GB | ¥2,440 a year | rclone | Ruled out earlier by choice |
| pCloud, 500 GB | $49.99 a year or $219 once (US) | rclone | Support is rated weak |
| Ente, 200 GB | $59.88 a year (US) | Has its own tool, not checked | Costs the most per year |

**Whatever is chosen, keep a second copy on an external drive.**

### Amazon Photos facts

- **No public upload API.** rclone removed its Amazon Drive support when that service closed at the end of 2023. See [unofficial tools](#unofficial-upload-tools).
- Keeps original size and format.
- The website refuses files over 2 GB. The desktop app takes them, but one user then couldn't play or download theirs.
- On iPhone, users report that it only uploads while the app is on screen.
- **Cancelling Prime** drops storage to 5 GB. After 180 days over the limit, files are deleted, newest uploads first. The paid 100 GB plan doesn't depend on Prime.
- No Prime discount on the 100 GB plan was found.

### Straight from AWS

Sending from a temporary server in AWS is faster than going through home, and 72 GB fits in the free 100 GB. None of these has been run yet.

| Route | Official | Checked? | Catch |
|---|---|---|---|
| Server to **Dropbox** with rclone | Yes | **Contents** | Less of a photo app |
| **Windows** server to **Amazon Photos**, with Amazon's website or desktop app | Yes | Counts, and a few files downloaded back | Sign in and click through Remote Desktop |
| Server to **Amazon Photos** with an [unofficial tool](#unofficial-upload-tools) | **No** | Fingerprints (MD5) | Needs login cookies on the server. Never proven in Japan |

- Sign in to Amazon yourself, on the server. Never put the password or cookies in a script, a chat or this repo.
- Amazon may ask for extra verification, because the sign-in comes from a new place.
- Sign out before deleting the server.

### Unofficial upload tools

Checked 29 December 2026 by reading their code. None was run. They use the private service behind the Amazon Photos website, with your browser's sign-in cookies.

| Tool | Proven where | Notes |
|---|---|---|
| [aphotos](https://github.com/thedavidweng/amazon-photos) (Go) | US only | Lists Japan as experimental. Started October 2026, very active, almost no users yet |
| [panzerchris/amazon_photos](https://github.com/panzerchris/amazon_photos) (Python) | One UK account | Repaired November 2026. Lists Japan's cookie names, untested |
| [trevorhobenshield/amazon_photos](https://github.com/trevorhobenshield/amazon_photos) (Python) | Mixed reports | The original. Users disagree on whether it still works |

**Amazon's terms matter here.** The Amazon.co.jp conditions of use have a section on agents. It covers any software that acts for you, and says it must identify itself on every request and stop if Amazon says so. By default, all three tools claim to be a normal browser, which doesn't fit that. Amazon can suspend an account that breaks its terms.

- Use a tool that identifies itself honestly, try one file first, and stop if Amazon refuses.
- The cookies can give access to the whole Amazon account. Keep them out of repos, scripts and chats. A `SecureString` in AWS Parameter Store works. Delete it and sign out of Amazon afterwards.
- The safe alternative is Amazon's own website or app on the Windows server.

### Making videos smaller

Only needed for a small limit such as Prime's 5 GB. Tested on 2 seconds of one well-lit 1080p camcorder video (originally about 18 Mbps), with H.265, x265 preset `slow`:

| CRF | Mbps | SSIM (1 is identical) | PSNR | All 24.9 GB of video, estimated |
|---|---|---|---|---|
| 22 | 5.6 | 0.983 | 42.9 dB | About 8 GB |
| **26** | 3.0 | 0.977 | 41.5 dB | About 4.3 GB |
| 28 | 2.2 | 0.973 | 40.8 dB | About 3.2 GB |

At CRF 26 the difference was hard to see even zoomed in. Dark or shaky video will do worse. The `.MOV` files, about half the total, couldn't be measured. Compression can't be undone, so keep the originals.

## Plan

Nothing here has been run yet.

1. Start a small temporary server in the **same AWS region** as the bucket. Copying from S3 to it is free, apart from the retrieval fee.
2. Copy the `.hbk` folder to it, run `test`, then `restore --skip-duplicates`.
3. Buy the Amazon Photos 100 GB plan first, then send the result [straight from AWS](#straight-from-aws). This uses AWS's free 100 GB, not the home connection. Compare the counts and download a few files back.
4. If the new home is Dropbox instead, check the contents, not just the sizes. From a normal folder, plain `rclone check` does this:

   ```bash
   rclone copy ./restored dropbox:Photos --checksum --retries 10 --low-level-retries 20
   rclone check ./restored dropbox:Photos --one-way
   ```

5. Make the external drive copy and check it against the fingerprints. This is a second download, so take it from Dropbox if the photos are there. From AWS, wait until the next month to stay inside the free 100 GB:

   ```bash
   rclone copy <remote>:Photos <drive>/Photos --checksum --retries 10
   rclone checksum sha256 ./restored/SHA256SUMS <drive>/Photos --one-way
   ```

6. Look at photos and videos from several folders, then delete the server, its disk and the bucket.

rclone skips finished files if it's run again. A file that was cut off starts again from the beginning.

## What we learned

1. **Look before you download.** Listing the bucket cost almost nothing and answered most questions: 71 GB, no Glacier, not encrypted.
2. **The size decides the price.** Under 100 GB, getting data out of AWS is nearly free. Most advice about AWS exit fees didn't apply.
3. **You can test a backup without downloading it.** S3 can send part of a file, so a few photos were rebuilt from about 1 MB of data.
4. **A `.hbk` isn't locked to Synology.** If it isn't encrypted, the format can be read with a short script.
5. **Checksums inside the backup are the real proof.** "The app opened it" isn't.
6. **Check for a command-line way in before choosing a service.** Amazon Photos looked cheapest until it turned out nothing could verify the upload.
7. **Read the service's terms before using an unofficial tool.** All three found here pretend to be a browser.
8. **A free perk can be a trap.** Unlimited photos with Prime last only as long as Prime does.
9. **Backups nobody can open are easy to forget.** This one sat for five years. Prefer plain files, and open a few once a year.
10. **Don't use the AWS root account for this.** It works, but it can delete everything. A user with `AmazonS3ReadOnlyAccess` is enough for looking.

## Using Claude for this

- The **AWS MCP** connector connects without a login at first, because reading AWS documentation doesn't need one. The sign-in only appears when Claude first tries to look at the account.
- The connector user also needs the policy `AWSMCPSignInOAuthAccessPolicy`.
- Scripts run through the connector can't return more than about 2 MB each time, so it's fine for testing pieces but not for moving the backup.
- Disconnect it when finished.

## Still to do

As of 29 December 2026:

- [ ] Buy the 100 GB plan and test one file
- [ ] Restore everything and check it
- [ ] Copy it to the new home and to an external drive
- [ ] Look at photos and videos from several folders
- [ ] Delete the server and the bucket
- [ ] Disconnect the AWS connector from Claude

## References

- [AWS: S3 pricing](https://aws.amazon.com/s3/pricing/)
- [AWS: free data transfer when moving out](https://aws.amazon.com/blogs/aws/free-data-transfer-out-to-internet-when-moving-out-of-aws/)
- [AWS: CloudFront pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/)
- [Synology: Hyper Backup Explorer](https://kb.synology.com/en-global/DSM/help/HyperBackupExplorer/hyperbackupexplorer?version=7)
- [hbkit](https://pypi.org/project/hbkit/), whose notes on the format made the script possible
- [rclone: checksum](https://rclone.org/commands/rclone_checksum/)
- [rclone: Amazon Drive removed](https://rclone.org/amazonclouddrive/)
