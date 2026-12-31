param([switch]$Release)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$flags=@('/nologo','/platform:x64','/optimize+','/codepage:65001','/target:winexe','/win32manifest:app\atelier.manifest','/reference:System.Web.Extensions.dll','/reference:Microsoft.Web.WebView2.WinForms.dll','/reference:Microsoft.Web.WebView2.Core.dll')
if(Test-Path -LiteralPath app\atelier.ico){$flags+='/win32icon:app\atelier.ico'}
Copy-Item -Path build\*.dll -Destination . -Force
if($Release){$flags+='/out:MMDAtelier.exe'}else{$flags+='/out:AtelierQA.exe';$flags+='/define:QA'}
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" @flags app\*.cs
if($LASTEXITCODE -ne 0){throw 'C# build failed'}
