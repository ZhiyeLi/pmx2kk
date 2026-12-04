param([Parameter(Mandatory=$true)][string]$Game,[Parameter(Mandatory=$true)][string]$Workspace,[Parameter(Mandatory=$true)][string]$Dependencies)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'game_profile.ps1')
$profile=Get-GameProfile $Game
$source=(Resolve-Path -LiteralPath $Game).Path
$target=[IO.Path]::GetFullPath((Join-Path $Workspace 'calibration-game'))
if($target.StartsWith($source+'\') -or $source.StartsWith($target+'\') -or $source -eq $target){throw 'Calibration must use a separate directory'}
New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach($name in $profile.Files){Copy-Item -LiteralPath (Join-Path $source $name) -Destination (Join-Path $target $name)}
foreach($name in $profile.Directories){
 $link=Join-Path $target $name
 if(Test-Path -LiteralPath $link){if((Get-Item -LiteralPath $link).Target -ne (Join-Path $source $name)){throw 'Existing calibration junction points to a different game'}}
 else {New-Item -ItemType Junction -Path $link -Target (Join-Path $source $name) | Out-Null}
}
Get-ChildItem -LiteralPath $Dependencies -Force | Copy-Item -Destination $target -Recurse -Force
foreach($part in @('UserData/config','UserData/chara/female','UserData/chara/male','UserData/coordinate','UserData/Studio/scene','BepInEx/config','mods')){New-Item -ItemType Directory -Force -Path (Join-Path $target $part) | Out-Null}
$config=Join-Path $target 'BepInEx/config/BepInEx.cfg'
if(-not (Test-Path -LiteralPath $config)){[IO.File]::WriteAllText($config,"[Logging.Disk]`r`nWriteUnityLog = true`r`n")}
$managed=Join-Path $target ($profile.Maker+'_Data/Managed')
$compile=@('/nologo','/noconfig','/target:library','/nostdlib','/optimize+',('/out:'+(Join-Path $target 'BepInEx/plugins/PMX2KK.Calibration.dll')))
$compile+=@(Get-GameReferences $managed)
foreach($name in @('BepInEx.dll')){$compile+=('/reference:'+(Join-Path $target ('BepInEx/core/'+$name)))}
foreach($name in @(($profile.Kind+'API.dll'),($profile.Kind+'ABMX.dll'))){
 $matches=@(Get-ChildItem -LiteralPath (Join-Path $target 'BepInEx/plugins') -Recurse -Filter $name)
 if($matches.Count -ne 1){throw ('Expected one dependency '+$name)}
 $compile+=('/reference:'+$matches[0].FullName)
}
$compile+=(Join-Path $PSScriptRoot 'CalibrationProbe046.cs')
& (Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe') @compile
if($LASTEXITCODE -ne 0){throw 'Calibration probe build failed'}
Write-Output $target
