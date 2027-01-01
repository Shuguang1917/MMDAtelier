# Rebuild the optional Win64 preview worker using Zig 0.13 and the upstream 2.75 source ZIP.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Zig,
    [string]$Archive = (Join-Path $PSScriptRoot 'bullet275\archive.zip'),
    [string]$Output = (Join-Path $PSScriptRoot '..\core\physics275.exe')
)
$ErrorActionPreference='Stop'
$Zig=(Resolve-Path -LiteralPath $Zig).Path
$Archive=(Resolve-Path -LiteralPath $Archive).Path
$Output=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
$expected='FE2E369593B034C00A1245676EDD8417A58C8030A94E061220F0C228CA61FE8F'
if((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ne $expected) {
    throw 'Expected the original bullet-2.75.zip from the Google Code archive.'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$work=Join-Path $PSScriptRoot ('bullet275\build-'+[Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($work)
[IO.Compression.ZipFile]::ExtractToDirectory($Archive,$work)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'physics275.cpp') -Destination (Join-Path $work 'worker.cpp')
Push-Location -LiteralPath $work
try {
    $src='bullet-2.75/src'
    # Preserve upstream line endings and copyright. The pointer cast in
    # Bullet 2.75's allocator assumes sizeof(unsigned long)==sizeof(void*).
    $source=(Resolve-Path -LiteralPath "$src/LinearMath/btAlignedAllocator.cpp").Path
    $encoding=[Text.Encoding]::GetEncoding(28591)
    $old=[IO.File]::ReadAllText($source,$encoding)
    $fixed=$old.Replace('unsigned long offset;', 'size_t offset;').Replace('(unsigned long)(real + ', '(size_t)(real + ')
    if($fixed -eq $old) { throw 'Unexpected allocator source.' }
    [IO.File]::WriteAllText($source, "// MMD Atelier Win64 modification: use size_t for alignment offsets and address casts."+[Environment]::NewLine+$fixed,$encoding)
    $files=Get-ChildItem "$src/BulletDynamics","$src/BulletCollision","$src/LinearMath" -Recurse -Filter '*.cpp' |
        Where-Object {$_.Name -notmatch 'btBullet.*Common|bt.*C_API|Spu'} |
        Sort-Object FullName | ForEach-Object {Resolve-Path -Relative -LiteralPath $_.FullName}
    & $Zig c++ -std=c++14 -w -fno-exceptions -O2 -s -I $src worker.cpp @files -o physics275.exe
    if($LASTEXITCODE -ne 0) { throw "Zig exited with $LASTEXITCODE" }
    Copy-Item -LiteralPath '.\physics275.exe' -Destination $Output -Force
    Get-FileHash -LiteralPath $Output -Algorithm SHA256
} finally {
    Pop-Location
}
