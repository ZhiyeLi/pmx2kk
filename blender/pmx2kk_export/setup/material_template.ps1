param([Parameter(Mandatory=$true)][string]$Game,[Parameter(Mandatory=$true)][string]$Sb3,[Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../engine/backend/runtime.ps1') -Sb3 $Sb3
$copy=$Output+'.source.unity3d'
Copy-Item -LiteralPath (Join-Path $Game 'abdata/studio/mat/00.unity3d') -Destination $copy
$p=New-Object UnityPlugin.UnityParser $copy
$e=New-Object UnityPlugin.Unity3dEditor ($p,$false);$null=$e.GetAssetNames($false)
$materials=@($p.Cabinet.Components | Where-Object {$_.classID2 -eq [UnityPlugin.UnityClassID]::Material})
$selected=$null
foreach($info in $materials){
 $m=$p.Cabinet.LoadComponent($info.pathID)
 $props=@($m.m_SavedProperties.m_TexEnvs.Key.name)
 if($props -contains '_MainTex' -and $props -contains '_AnotherRamp' -and $props -contains '_PatternMask1'){$selected=$m;break}
}
if($null -eq $selected){$p.Dispose();throw 'Native Studio toon material not found in this KK version'}
$p.Dispose()
Copy-Item -LiteralPath $copy -Destination $Output -Force
