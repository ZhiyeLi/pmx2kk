param([string]$Job,[string]$Out)
$ErrorActionPreference='Stop'
trap { $_.Exception.ToString();exit 1 }
$r=Get-Content -LiteralPath (Join-Path $Job 'recipe.json') -Raw -Encoding UTF8|ConvertFrom-Json
. (Join-Path $PSScriptRoot '../pmx2kk_export/engine/backend/runtime.ps1') -Sb3 $r.sb3
$p=New-Object UnityPlugin.UnityParser (Join-Path $Job ('package/abdata/chara/pmx2kk/'+$r.identity.key+'/face.unity3d'))
$e=New-Object UnityPlugin.Unity3dEditor ($p,$false);$names=$e.GetAssetNames($false)
$va=Open-Prefab $p $e $names ('p_'+$r.identity.key+'_face');$anim=New-Object UnityPlugin.AnimatorEditor $va
$rend=@($anim.Meshes|Where-Object {$_.m_Mesh.instance.m_Name -like 'PMX2KK_SourceHead*'})[0]
$mesh=New-Object 'UnityPlugin.Operations+vMesh' ($rend,$true,$false)
$dump=@{shapes=$rend.m_Mesh.instance.m_Shapes;positions=@($mesh.submeshes | ForEach-Object {$_.vertexList | ForEach-Object {@($_.position.X,$_.position.Y,$_.position.Z)}})}
$dump | ConvertTo-Json -Depth 12 -Compress | Set-Content -LiteralPath $Out -Encoding UTF8
$p.Dispose()
