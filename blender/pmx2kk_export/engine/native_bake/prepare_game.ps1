param([string]$Game,[string]$Workspace,[string]$Dependencies)
$ErrorActionPreference='Stop'
$source=(Resolve-Path -LiteralPath $Game).Path
$workspacePath=[IO.Path]::GetFullPath($Workspace)
$target=Join-Path $workspacePath 'calibration-game'
if($source -eq $target -or $source.StartsWith($target+'\')){throw 'Asset bake must use a separate private directory'}
if(Test-Path -LiteralPath $target){throw 'Asset bake directory already exists; start a fresh export'}
New-Item -ItemType Directory -Path $target | Out-Null
# Copy only named executables. Junctions only reference read-only game assets;
# never copy player plugins, cards, mods or recursively traverse the game root.
foreach($name in @('Koikatu.exe','CharaStudio.exe')){Copy-Item -LiteralPath (Join-Path $source $name) -Destination (Join-Path $target $name)}
foreach($name in @('abdata','Koikatu_Data','CharaStudio_Data')){New-Item -ItemType Junction -Path (Join-Path $target $name) -Target (Join-Path $source $name) | Out-Null}
Get-ChildItem -LiteralPath $Dependencies -Force | Copy-Item -Destination $target -Recurse -Force
foreach($part in @('UserData/config','UserData/chara/female','UserData/chara/male','UserData/coordinate','UserData/Studio/scene','BepInEx/config','mods')){New-Item -ItemType Directory -Force -Path (Join-Path $target $part) | Out-Null}
[IO.File]::WriteAllText((Join-Path $target 'BepInEx/config/BepInEx.cfg'),"[Logging.Disk]`r`nWriteUnityLog = true`r`n")
