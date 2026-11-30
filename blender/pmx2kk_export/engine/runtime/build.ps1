param([Parameter(Mandatory=$true)][string]$Game,[Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference='Stop'
$managed=Join-Path $Game 'CharaStudio_Data/Managed'
$args=@('/nologo','/noconfig','/target:library','/nostdlib','/optimize+',('/out:'+$Output))
foreach($ref in @('mscorlib.dll','System.dll','System.Core.dll','UnityEngine.dll','Assembly-CSharp.dll','Assembly-CSharp-firstpass.dll')){$args+=('/reference:'+(Join-Path $managed $ref))}
foreach($ref in @('BepInEx.dll','0Harmony.dll')){$args+=('/reference:'+(Join-Path $Game ('BepInEx/core/'+$ref)))}
$args+=('/reference:'+(Join-Path $Game 'BepInEx/plugins/LitJSON.dll'))
foreach($ref in @('plugins/KKABMX.dll','plugins/KKAPI.dll')){$args+=('/reference:'+(Join-Path $Game ('BepInEx/'+$ref)))}
foreach($name in @('SourceHeadBridge.cs','Integration35.cs','SeamColor35.cs','PhysicsContact35.cs','CollisionShape42.cs','CollarMorph35.cs','NativeMotion39.cs','ContactSkin41.cs','ClothCoupling41.cs','RuntimeCompatibility41.cs')){$args+=(Join-Path $PSScriptRoot $name)}
& (Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe') @args
if($LASTEXITCODE -ne 0){throw 'Source head bridge compile failed'}

