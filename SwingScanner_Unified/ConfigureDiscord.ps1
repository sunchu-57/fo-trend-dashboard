param([string]$Revision,[string]$Manifest)
$ErrorActionPreference='Stop'
$root=Join-Path $env:LOCALAPPDATA 'MorningTrade\SwingScanner_Unified'
$task=Get-ScheduledTask -TaskName 'SwingScanner Unified 5017' -ErrorAction SilentlyContinue
if($task -and $task.Actions[0].WorkingDirectory){$root=$task.Actions[0].WorkingDirectory}
if(!(Test-Path -LiteralPath "$root\SwingScanner.py")){throw 'Existing scanner folder missing'}
$cloud=Test-Path -LiteralPath "$root\cloud-alerts.flag"
$laptop=Test-Path -LiteralPath "$root\laptop.flag"
if($cloud -or ($laptop -and (Test-Path -LiteralPath "$root\paired.flag"))){
    Write-Host "Laptop flag = $laptop. Cloud sender selected = $cloud. Pairing settings will stay unchanged."
    if((Read-Host 'Only if no other computer or cloud service sends these alerts, type YES to use this PC') -ne 'YES'){throw 'Sender settings unchanged.'}
}
$endpoint='http://127.0.0.1:5017/automation'
$info=Invoke-RestMethod $endpoint -TimeoutSec 5
if($info.version -in @('swing-4.8','swing-4.8.1','swing-4.8.2','swing-4.8.3','swing-4.9')){
    if($Revision -notmatch '^[a-f0-9]{40}$' -or $Manifest -notmatch '^[a-f0-9]{64}$'){throw 'Install 4.9.1 first'}
    $dir=Join-Path $env:TEMP ('Swing-'+[guid]::NewGuid())
    New-Item -ItemType Directory -Path $dir | Out-Null
    try {
        Write-Host 'Installing 4.9.1 in the existing scanner folder. Port 5017 will restart.'
        Invoke-WebRequest -UseBasicParsing "https://codeload.github.com/sunchu-57/fo-trend-dashboard/zip/$Revision" -OutFile "$dir\release.zip"
        $part="fo-trend-dashboard-$Revision/SwingScanner_Unified"
        tar.exe -xf "$dir\release.zip" -C $dir $part
        if($LASTEXITCODE){throw 'Archive extraction failed'}
        $src=Join-Path $dir $part
        $list="$src\Release.sha256"
        if((Get-FileHash -LiteralPath $list).Hash -ne $Manifest){throw 'Release mismatch'}
        foreach($line in Get-Content -LiteralPath $list){
            $hash,$name=$line -split '  ',2
            if((Get-FileHash -LiteralPath "$src\$name").Hash -ne $hash){throw "Verification failed for $name"}
        }
        & ([scriptblock]::Create((Get-Content -LiteralPath "$src\Update.ps1" -Raw))) -Source $src -Destination $root
        $info=Invoke-RestMethod $endpoint -TimeoutSec 5
    } finally {Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue}
}
if($info.version -ne 'swing-4.9.1'){throw 'Expected scanner 4.9.1. Webhook unchanged.'}
$private=Join-Path $env:LOCALAPPDATA 'SwingScanner'
$file=Join-Path $private 'hook.dpapi'
function Test-ScannerWebhook($secure){
    try {
        $url=[Net.NetworkCredential]::new('local',$secure).Password.Trim()
        if($url -cnotmatch '^https://discord\.com/api/webhooks/(\d+)/[\w.-]+$'){return $false}
        $id=$Matches[1]
        $check=Invoke-RestMethod -Uri $url -Method Get -MaximumRedirection 0 -TimeoutSec 10 -Verbose:$false
        return ($check.id -eq $id -and $check.channel_id)
    } catch {return $false}
}
$secret=$null
if(Test-Path -LiteralPath $file){
    try {$secret=ConvertTo-SecureString ((Get-Content -LiteralPath $file -Raw).Trim())}catch{}
}
if(!$secret -or !(Test-ScannerWebhook $secret)){
    $secret=Read-Host 'Paste the Discord channel webhook URL here (hidden), then press Enter' -AsSecureString
    if(!(Test-ScannerWebhook $secret)){throw 'Discord could not validate the webhook. Saved settings unchanged.'}
    New-Item -ItemType Directory -Path $private -Force | Out-Null
    ConvertFrom-SecureString $secret | Set-Content -LiteralPath $file -Encoding Ascii
}
$secret.Dispose()
if($cloud){
    $backup='cloud-alerts.disabled-'+[guid]::NewGuid()
    Rename-Item -LiteralPath "$root\cloud-alerts.flag" -NewName $backup
}
if($laptop){New-Item -ItemType File -Path "$root\local-discord.flag" -Force | Out-Null}
Write-Host 'Webhook validated. No test message sent.' -ForegroundColor Green
if(!$info.discord){
    try {Invoke-RestMethod -Method Post -Headers @{'Origin'='http://127.0.0.1:5017';'X-Local'='1'} -Uri 'http://127.0.0.1:5017/scan' -TimeoutSec 4 | Out-Null}catch{}
}
for($i=0;$i -lt 12;$i++){
    $info=Invoke-RestMethod $endpoint -TimeoutSec 5
    if($info.discord -and $info.version -eq 'swing-4.9.1'){Write-Host 'Discord enabled - NIFTY + Swing + Intraday' -ForegroundColor Green;return}
    Start-Sleep -Seconds 2
}
Write-Host 'Webhook saved. Check Discord status after the next scan.' -ForegroundColor Yellow
