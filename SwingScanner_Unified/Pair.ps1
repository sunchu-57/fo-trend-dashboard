param([Parameter(Mandatory=$true)][string]$Source)
$ErrorActionPreference='Stop'
$role=Read-Host 'Type D for desktop or L for laptop'
if ($role -notin @('D','L')) {throw 'Choose D or L'}
$lap=$role -eq 'L'
$private=Join-Path $env:LOCALAPPDATA 'SwingScanner'
$file=Join-Path $private 'pair.dpapi'
$root=Join-Path $env:LOCALAPPDATA 'MorningTrade\SwingScanner_Unified'
if (!$lap) {
    $old='C:\Users\DELL\MorningTrade\SwingScanner_Unified'
    if (Test-Path "$old\SwingScanner.py") {$root=$old}
    if (Test-Path "$root\laptop.flag") {throw 'This is a laptop installation. Run desktop setup on the other computer.'}
    $interfaces=@(Get-NetConnectionProfile | Where-Object NetworkCategory -eq Private | Select-Object -ExpandProperty InterfaceIndex)
    $ip=Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceIndex -in $interfaces -and $_.IPAddress -match '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)' } | Select-Object -First 1 -ExpandProperty IPAddress
    if (!$ip) {throw 'Connect the desktop to your trusted private home network before pairing.'}
    $key=New-Object byte[] 32
    $rng=[System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($key)
    $rng.Dispose()
    $secret=[BitConverter]::ToString($key).Replace('-','')
    if (Test-Path $file) {
        $stored=ConvertTo-SecureString ((Get-Content $file -Raw).Trim())
        $secret=([Net.NetworkCredential]::new('local',$stored).Password -split '/')[-1]
    }
    $code="$env:COMPUTERNAME/$ip/$secret"
    $secure=ConvertTo-SecureString $code -AsPlainText -Force
    Write-Host 'Approve the Windows prompt for desktop pairing on private networks only, TCP 15017 on the local subnet.'
    $firewall=@'
$ErrorActionPreference='Stop'
$rule='SwingScannerReadOnly15017'
if (!(Get-NetFirewallRule -Name $rule -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name $rule -DisplayName 'SwingScanner paired results' -Profile Private -Direction Inbound -Action Allow -Protocol TCP -LocalPort 15017 -RemoteAddress LocalSubnet | Out-Null
}
'@
    $encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($firewall))
    $proc=Start-Process powershell.exe -ArgumentList "-NoProfile -EncodedCommand $encoded" -Verb RunAs -Wait -PassThru
    if ($proc.ExitCode -ne 0) {throw 'Pairing rule failed. Scanner files unchanged.'}
} else {
    $secure=Read-Host 'Paste the private pairing code shown on the desktop' -AsSecureString
    $code=[Net.NetworkCredential]::new('local',$secure).Password
}
if ($code -notmatch '^[A-Za-z0-9_-]{1,63}/[0-9.]{7,15}/[A-F0-9]{64}$') {throw 'Invalid pairing code'}
$items=foreach ($line in Get-Content -LiteralPath "$Source\Release.sha256") {
    $sig,$name=$line -split '  ',2
    if ($name -notmatch '^[A-Za-z0-9_.-]+$' -or (Get-FileHash -LiteralPath "$Source\$name" -Algorithm SHA256).Hash -ne $sig) {throw 'Package verification failed'}
    $name
}
New-Item -ItemType Directory -Force -Path $private,$root | Out-Null
$backup=Join-Path $root ('backup-'+(Get-Date -Format yyyyMMddHHmmss))
New-Item -ItemType Directory -Force -Path $backup | Out-Null
foreach ($name in ($items + 'Release.sha256')) {
    if (Test-Path -LiteralPath "$root\$name") {Copy-Item -LiteralPath "$root\$name" -Destination $backup}
    Copy-Item -LiteralPath "$Source\$name" -Destination $root -Force
}
ConvertFrom-SecureString $secure | Set-Content -LiteralPath $file -Encoding Ascii
New-Item -ItemType File -Path "$root\paired.flag" -Force | Out-Null
& ([scriptblock]::Create((Get-Content -LiteralPath "$root\Setup.ps1" -Raw))) -Root $root -Laptop:$lap
if (!$lap) {
    Write-Host 'Private pairing code for the laptop only. Keep it out of chat and screenshots.' -ForegroundColor Yellow
    Write-Host $code -ForegroundColor Green
} else {
    Write-Host 'Check the source above the stock list. Desktop synced means pairing is working.'
}
