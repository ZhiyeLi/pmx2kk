param([string]$Game,[string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../setup/game_profile.ps1')
$managed=Join-Path $Game 'CharaStudio_Data/Managed'
$compile=@('/nologo','/noconfig','/target:library','/nostdlib','/optimize+',('/out:'+$Output))
$compile+=@(Get-GameReferences $managed)
foreach($name in @('BepInEx.dll')){$compile+=('/reference:'+(Join-Path $Game ('BepInEx/core/'+$name)))}
foreach($name in @('LitJSON.dll')){
 $found=@(Get-ChildItem -LiteralPath (Join-Path $Game 'BepInEx/plugins') -Recurse -Filter $name)
 if($found.Count -ne 1){throw ('Expected one dependency '+$name)}
 $compile+=('/reference:'+$found[0].FullName)
}
$compile+=(Join-Path $PSScriptRoot 'AssetCapture.cs')
& (Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe') @compile
if($LASTEXITCODE -ne 0){throw 'Native asset capture compile failed'}
