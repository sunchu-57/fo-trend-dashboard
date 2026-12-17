param([string]$Root)
$ErrorActionPreference='Stop'
$remote='https://github.com/sunchu-57/fo-trend-dashboard.git'
$branch='swingscanner-unified-automation'
$stage=Join-Path $env:TEMP ('SwingScanner-'+[guid]::NewGuid())
function Invoke-ScannerGit {
    & git.exe @args
    if ($LASTEXITCODE) {throw 'GitHub upload incomplete. Check Git sign-in and repository access.'}
}
if (!(Get-Command git.exe -ErrorAction SilentlyContinue)) {throw 'Git for Windows is needed for GitHub publishing.'}
Invoke-ScannerGit clone --depth 1 --single-branch --branch main $remote $stage
Push-Location $stage
try {
    Invoke-ScannerGit switch -c $branch
    $dest=Join-Path $stage 'SwingScanner_Unified'
    New-Item -ItemType Directory -Path $dest | Out-Null
    foreach($line in Get-Content -LiteralPath "$Root\Release.sha256"){
        $hash,$name=$line -split '  ',2
        if ($name -notmatch '^[A-Za-z0-9_.-]+$' -or (Get-FileHash -LiteralPath "$Root\$name").Hash -ne $hash){throw 'Release verification failed. No upload.'}
        Copy-Item -LiteralPath "$Root\$name" -Destination $dest
    }
    Invoke-ScannerGit add -f -- SwingScanner_Unified
    Invoke-ScannerGit -c user.name=SwingScanner -c user.email=swingscanner@users.noreply.github.com commit -m 'Add SwingScanner desktop automation and offline checks'
    Invoke-ScannerGit push origin "HEAD:refs/heads/$branch"
    Write-Host "Published https://github.com/sunchu-57/fo-trend-dashboard/tree/$branch/SwingScanner_Unified"
} finally {Pop-Location}
