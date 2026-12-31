param([string]$Target = '', [string]$Test = 'desktop.js')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
if(-not $Target){$Target=$root}
$Target=(Resolve-Path -LiteralPath $Target).Path
$scriptPath=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot $Test)).Path
$work=Join-Path $root ('build\qa-'+[Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $work|Out-Null
$oldData=$env:MMD_QA_DATA
$oldScript=$env:MMD_QA_SCRIPT
try{
    $env:MMD_QA_DATA=$work
    $env:MMD_QA_SCRIPT=$scriptPath
    $qa=Join-Path $Target 'AtelierQA.exe'
    if(-not (Test-Path -LiteralPath $qa)){throw 'Build QA first.'}
    $proc=Start-Process -FilePath $qa -WorkingDirectory $Target -WindowStyle Hidden -PassThru
    Write-Output "Test process $($proc.Id)"
    Write-Output "Output directory $work"
    if(-not $proc.WaitForExit(145000)){throw 'Desktop test did not finish'}
    $log=Join-Path $work 'qa.jsonl'
    if(-not(Test-Path -LiteralPath $log)){throw 'Test did not produce a log'}
    $rows=@(Get-Content -LiteralPath $log -Encoding utf8|ForEach-Object{(ConvertFrom-Json -InputObject $_).msg})
    if($proc.ExitCode -ne 0 -or $rows[-1] -ne 'passed'){throw ('Test failed. '+$rows[-1])}
    if(@($rows|Where-Object {$_.errors -or $_.problems}).Count){throw 'Errors or overflow in UI snapshots'}
    $n=@($rows|Where-Object {$_.job}).Count
    Write-Output "Desktop test passed. Export jobs $n"
}finally{
    $env:MMD_QA_DATA=$oldData
    $env:MMD_QA_SCRIPT=$oldScript
}
