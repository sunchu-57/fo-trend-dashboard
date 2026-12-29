param([Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-f]{40}$')][string]$Revision)
$ErrorActionPreference='Stop'
$base='http://127.0.0.1:5017'
$taskName='SwingScanner Unified 5017'
$task=Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
$old=$null
try {$old=Invoke-RestMethod "$base/automation" -TimeoutSec 4} catch {}
Write-Host "Computer $env:COMPUTERNAME. Running version before update = $($old.version)"
if($task){
    $root=$task.Actions[0].WorkingDirectory
    if($root -and (Test-Path -LiteralPath "$root\single.py")){
        Select-String -LiteralPath "$root\single.py" -Pattern '^VERSION=' | Select-Object -ExpandProperty Line
    }
    Get-ScheduledTaskInfo -TaskName $taskName | Format-List LastRunTime,LastTaskResult,NextRunTime
}
if($old.version -ne 'swing-4.9.1'){
    $dir=Join-Path $env:TEMP ('Swing5017-'+[guid]::NewGuid())
    New-Item -ItemType Directory -Path $dir | Out-Null
    try {
        $repo='sunchu-57/fo-trend-dashboard'
        Invoke-WebRequest -UseBasicParsing "https://codeload.github.com/$repo/zip/$Revision" -OutFile "$dir\release.zip"
        $part="fo-trend-dashboard-$Revision/SwingScanner_Unified"
        tar.exe -xf "$dir\release.zip" -C $dir $part
        if($LASTEXITCODE){throw 'Extraction failed'}
        $src=Join-Path $dir $part
        Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/$repo/$Revision/SwingScanner_Unified/Release.sha256" -OutFile "$dir\expected"
        if((Get-FileHash "$dir\expected").Hash -ne (Get-FileHash "$src\Release.sha256").Hash){throw 'Manifest mismatch'}
        foreach($line in Get-Content -LiteralPath "$src\Release.sha256"){
            $hash,$name=$line -split '  ',2
            if($name -notmatch '^[A-Za-z0-9_.-]+$' -or (Get-FileHash -LiteralPath "$src\$name").Hash -ne $hash){throw "Failed verification for $name"}
        }
        & ([scriptblock]::Create((Get-Content -LiteralPath "$src\Update.ps1" -Raw))) -Source $src
    } finally {Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue}
} else {
    Invoke-RestMethod "$base/show" -Method Post -Headers @{Origin=$base;'X-Local'='1'} | Out-Null
}
Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue | Format-List TaskName,State
Invoke-RestMethod "$base/automation" -TimeoutSec 5 | Format-List version,role,peerVersion,serverIST,workerAlive,busy,localStatus,expected5,expected15,lastAttempt,lastSuccessfulScan,discord
