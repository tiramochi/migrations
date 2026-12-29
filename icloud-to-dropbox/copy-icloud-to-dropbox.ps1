# copy-icloud-to-dropbox.ps1
# Copies one iCloud Drive folder to Dropbox with rclone. Works in Windows PowerShell 5.1 and PowerShell 7.
# Only copies and checks. It never deletes anything in iCloud Drive or Dropbox.
# Installs rclone with winget if it is missing.
# Default mode is Preview, which copies nothing. See README.md for setup.

param(
    # Preview   = show what would be copied, change nothing
    # Copy      = copy new and changed files
    # Check     = compare file names and sizes
    # FullCheck = compare contents. Downloads every file from BOTH services
    [ValidateSet('Preview', 'Copy', 'Check', 'FullCheck')]
    [string]$Mode = 'Preview',

    # <remote>:<folder path>. Change these two defaults to your folders.
    [string]$Source = 'icloud:Videos',
    [string]$Destination = 'dropbox:Videos',

    # Optional flags, all off by default
    [string]$BwLimit = '',      # e.g. '4M', or '08:00,1M 23:00,off' for slow days and fast nights
    [switch]$VideosOnly,        # skip anything that isn't a video file
    [switch]$SkipExisting,      # never replace a file that is already in Dropbox

    [ValidateRange(1, 16)]
    [int]$Transfers = 2         # files copied at the same time
)

$ErrorActionPreference = 'Stop'

# ---- 1. rclone and both remotes ----
if (-not (Get-Command rclone -ErrorAction SilentlyContinue)) {
    Write-Host "rclone not found. Installing with winget..." -ForegroundColor Yellow
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "winget is not available. Install rclone manually: https://rclone.org/downloads/"
    }
    winget install --id Rclone.Rclone -e --accept-package-agreements --accept-source-agreements

    # Pick up the new PATH without opening a new window
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not (Get-Command rclone -ErrorAction SilentlyContinue)) {
        throw "rclone is still not found. If winget showed an error above, fix that first. Otherwise open a new PowerShell window and run this script again."
    }
}
Write-Host "OK: $(@(rclone version)[0])" -ForegroundColor Green

foreach ($path in $Source, $Destination) {
    if ($path -notmatch '^[^:\\/]{2,}:') {
        throw "'$path' must look like <remote>:<folder>, for example icloud:Videos"
    }
}

$remotes = @(rclone listremotes)
if ($LASTEXITCODE -ne 0) { throw "rclone could not read its config. Run 'rclone config'." }
foreach ($path in $Source, $Destination) {
    $remote = $path.Substring(0, $path.IndexOf(':') + 1)
    if ($remotes -notcontains $remote) {
        throw "Remote '$remote' is not set up. Run 'rclone config' (see README.md)."
    }
}

# ---- 2. Filters, shared by every mode ----
$filters = @()
if ($VideosOnly) {
    $filters += '--ignore-case', '--include', '*.{mp4,m4v,mov,avi,mkv,wmv,webm,mpg,mpeg,mts,m2ts,3gp,flv,ts}'
}

# ---- 3. Source size, which also proves the iCloud sign-in works ----
Write-Host "Reading $Source ..." -ForegroundColor Cyan
$sizeJson = rclone size $Source --json @filters
if ($LASTEXITCODE -ne 0) {
    throw "Could not read $Source. Check the folder name. If the sign-in expired, run 'rclone config reconnect $($Source.Substring(0, $Source.IndexOf(':') + 1))'."
}

$size = "$sizeJson" | ConvertFrom-Json
if ($size.count -eq 0) {
    throw "No matching files in $Source, so there is nothing to copy or check. Check the folder name and filters."
}
Write-Host ("Found {0} files, {1:N1} GB" -f $size.count, ($size.bytes / 1GB))

# ---- 4. Log file ----
# Logs list file names, so they stay out of this repo.
$logFolder = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'rclone-logs'
New-Item -ItemType Directory -Path $logFolder -Force | Out-Null
$log = Join-Path $logFolder ("icloud-to-dropbox-{0}-{1}.log" -f $Mode.ToLower(), (Get-Date -Format 'yyyyMMdd-HHmmss'))

# ---- 5. Build and run the command ----
if ($Mode -in 'Preview', 'Copy') {
    $rcloneArgs = @(
        'copy', $Source, $Destination
        '--transfers', $Transfers
        '--checkers', 4
        '--retries', 5
        '--retries-sleep', '30s'
        '--low-level-retries', 20
    )
    if ($BwLimit)      { $rcloneArgs += '--bwlimit', $BwLimit }
    if ($SkipExisting) { $rcloneArgs += '--ignore-existing' }

    if ($Mode -eq 'Preview') {
        $rcloneArgs += '--dry-run'
    }
    else {
        $rcloneArgs += '--progress', '--log-file', $log, '--log-level', 'INFO'
    }
}
else {
    # --one-way ignores extra files that exist only in Dropbox
    $rcloneArgs = @('check', $Source, $Destination, '--one-way', '--progress', '--log-file', $log, '--log-level', 'INFO')
    if ($Mode -eq 'FullCheck') {
        $rcloneArgs += '--download'
        if ($BwLimit) { $rcloneArgs += '--bwlimit', $BwLimit }
    }
    else {
        # iCloud Drive gives rclone no checksums, so size is all a quick check can compare
        $rcloneArgs += '--size-only'
    }
}
$rcloneArgs += $filters

Write-Host "Mode: $Mode   $Source -> $Destination" -ForegroundColor Cyan
rclone @rcloneArgs
$exitCode = $LASTEXITCODE

# ---- 6. Result ----
if ($Mode -ne 'Preview') { Write-Host "Log: $log" }

if ($exitCode -ne 0) {
    if ($Mode -in 'Check', 'FullCheck') {
        Write-Host "NOT OK: differences or errors found. Do not delete anything from iCloud Drive. See the log." -ForegroundColor Red
    }
    else {
        Write-Host "NOT OK: rclone stopped with exit code $exitCode. Fix the error, then run the same command again." -ForegroundColor Red
    }
    exit $exitCode
}

switch ($Mode) {
    'Preview'   { Write-Host "OK: preview only, nothing was copied. Add -Mode Copy to start." -ForegroundColor Green }
    'Copy'      { Write-Host "OK: copy finished. Now run with -Mode Check." -ForegroundColor Green }
    'Check'     { Write-Host "OK: every file is in the destination with the same size." -ForegroundColor Green }
    'FullCheck' { Write-Host "OK: every file has identical contents." -ForegroundColor Green }
}
