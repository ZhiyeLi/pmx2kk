param([Parameter(Mandatory=$true)][string]$Game)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Force -Path (Join-Path $root 'work') | Out-Null
$managed=Join-Path $game 'CharaStudio_Data/Managed'
$compilerArgs=@('/nologo','/noconfig','/target:library','/nostdlib','/optimize+',('/out:'+(Join-Path $root 'work/PMX2KK.SceneExportValidation.dll')))
foreach($name in @('mscorlib.dll','System.dll','System.Core.dll','UnityEngine.dll','Assembly-CSharp.dll','Assembly-CSharp-firstpass.dll')){$compilerArgs+=('/reference:'+(Join-Path $managed $name))}
foreach($name in @('core/BepInEx.dll','core/0Harmony.dll','plugins/KKAPI.dll','plugins/LitJSON.dll')){$compilerArgs+=('/reference:'+(Join-Path $game ('BepInEx/'+$name)))}
$compilerArgs+=(Join-Path $PSScriptRoot 'SceneExportProbe.cs')
$compilerArgs+=(Join-Path $PSScriptRoot 'StressAudit041.cs')
$compilerArgs+=(Join-Path $PSScriptRoot 'CollisionQuality42.cs')
$compilerArgs+=(Join-Path $PSScriptRoot 'JitterAudit43.cs')
$compilerArgs+=(Join-Path $PSScriptRoot 'ShapeAudit44.cs')
$compilerArgs+=(Join-Path $PSScriptRoot 'FollowAudit45.cs')
& (Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe') @compilerArgs
if($LASTEXITCODE -ne 0){throw 'Probe compile failed'}
