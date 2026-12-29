# Migrations

Notes and scripts from real file migrations: what worked, what it cost, and how to prove nothing was lost.

| Folder | What it does |
|---|---|
| [icloud-to-dropbox](icloud-to-dropbox/README.md) | Copy an iCloud Drive folder to Dropbox with rclone, and compare every file's contents. Includes [how to check any migration](icloud-to-dropbox/README.md#how-to-check-things) |
| [synology-hyper-backup-on-s3](synology-hyper-backup-on-s3/README.md) | Open an old Synology Hyper Backup stored on Amazon S3, without a Synology |

Each page says what was tested on real data and what wasn't. Prices were checked in December 2026.

**Never put passwords, access keys, `rclone.conf` or logs in this repo.** Logs list file names.
