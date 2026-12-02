param([string]$Workspace,[string]$Game,[string]$Sb3,[string]$ImplantTemplate)
$ErrorActionPreference='Stop'
trap { $_.Exception.ToString();$_.ScriptStackTrace;exit 1 }
. (Join-Path $PSScriptRoot '../backend/runtime.ps1') -Sb3 $Sb3
$refs=@('UnityBase.dll','UnityPlugin.dll')|ForEach-Object {Join-Path $sb3 ('plugins/'+$_)}
$refs+=@((Join-Path $sb3 'SlimDX.dll'),(Join-Path $sb3 'SB3Utility.dll'),'System.Core.dll')
Add-Type -Path (Join-Path $PSScriptRoot 'AssetWriter.cs') -ReferencedAssemblies $refs
$spec=Get-Content (Join-Path $Workspace 'assets/assets.json') -Raw -Encoding UTF8|ConvertFrom-Json
$implantParser=New-Object UnityPlugin.UnityParser $ImplantTemplate
$implantEditor=New-Object UnityPlugin.Unity3dEditor ($implantParser,$false);$null=$implantEditor.GetAssetNames($false)
$implant=@(@($implantParser.Cabinet.Components)|Where-Object classID2 -eq ([UnityPlugin.UnityClassID]::MonoBehaviour)|ForEach-Object {$implantParser.Cabinet.LoadComponent($_.pathID)}|Where-Object {$_.m_MonoScript.instance.m_ClassName -eq 'BoneImplantProcess'})[0]
if($null -eq $implant){throw 'Bone implant template missing'}
$hairParser=New-Object UnityPlugin.UnityParser (Join-Path $spec.bundle 'hair.unity3d');$he=New-Object UnityPlugin.Unity3dEditor ($hairParser,$false);$null=$he.GetAssetNames($false)
$dynamic=@(@($hairParser.Cabinet.Components)|Where-Object classID2 -eq ([UnityPlugin.UnityClassID]::MonoBehaviour)|ForEach-Object {$hairParser.Cabinet.LoadComponent($_.pathID)}|Where-Object {$_.m_MonoScript.instance.m_ClassName -eq 'DynamicBone'})[0]
function Ptr($target){return New-Object 'UnityPlugin.PPtr[UnityPlugin.Object]' -ArgumentList @(,$target)}
function Copy-Component($source,$go,$cab){
 $copy=$source.Clone($cab);$go.AddLinkedComponent($copy);$source.CopyTo($copy);$copy.m_GameObject=New-Object 'UnityPlugin.PPtr[UnityPlugin.GameObject]' -ArgumentList @(,$go)
 return ,$copy
}
foreach($item in $spec.items){
 $kind=$item.kind
 if($kind -eq 'face'){continue} # Face and its complete shape-key table are written by UnityPy.
 $input=if($kind -eq 'body'){(Join-Path $Game 'abdata/chara/oo_base.unity3d')}else{Join-Path $spec.bundle ($kind+'.unity3d')}
 $p=New-Object UnityPlugin.UnityParser $input;$e=New-Object UnityPlugin.Unity3dEditor ($p,$false);$names=$e.GetAssetNames($false);$p.InitTextures()
 if($kind -eq 'hair'){
  foreach($comp in @($p.Cabinet.Components|Where-Object classID2 -eq ([UnityPlugin.UnityClassID]::MonoBehaviour))){
   $mb=$p.Cabinet.LoadComponent($comp.pathID)
   if($mb.m_MonoScript.instance.m_ClassName -eq 'DynamicBone'){$mb.Parser.type.Find('m_Root').Value=Ptr $null}
  }
 }
 $suffixes=if($kind -eq 'face'){@('')}else{@('','_low')}
 foreach($suffix in $suffixes){
  $prefab=if($kind -eq 'body'){'p_cf_body_00'+$suffix}else{'p_'+$spec.key+'_'+$kind+$suffix}
  $va=Open-Prefab $p $e $names $prefab;$a=New-Object UnityPlugin.AnimatorEditor $va
  $proxyRoot=if($kind -eq 'face'){'cf_J_N_FaceRoot'}elseif($kind -eq 'hair'){'cf_J_hairF_top'}else{'cf_j_root'}
  foreach($bone in $item.bones){if($bone -notlike 'PM51_*' -and $a.GetFrameId($bone) -lt 0){$null=$a.CreateFrame($bone,$a.GetFrameId($proxyRoot))}}
  foreach($frame in $item.frames){
   $parent=$a.GetFrameId($frame.parent);if($parent -lt 0){throw ('Missing parent '+$frame.parent)}
   $id=$a.CreateFrame($frame.name,$parent);$t=$a.Frames[$a.GetFrameId($frame.name)]
   $matrix=New-Object SlimDX.Matrix
   for($row=0;$row -lt 4;$row++){for($col=0;$col -lt 4;$col++){$field='M'+($row+1)+($col+1);$matrix.$field=[single]$frame.local[$row*4+$col]}}
   $scale=[SlimDX.Vector3]::Zero;$rot=[SlimDX.Quaternion]::Identity;$pos=[SlimDX.Vector3]::Zero
   $null=$matrix.Decompose([ref]$scale,[ref]$rot,[ref]$pos);$t.m_LocalScale=$scale;$t.m_LocalRotation=$rot;$t.m_LocalPosition=$pos
  }
  foreach($implantSpec in $item.implants){
   $src=$a.Frames[$a.GetFrameId($implantSpec.source)];$dst=$a.Frames[$a.GetFrameId($implantSpec.target)]
   $mb=Copy-Component $implant $src.m_GameObject.instance $p.Cabinet
   $mb.Parser.type.Find('trfSrc').Value=Ptr $src;$mb.Parser.type.Find('trfDst').Value=Ptr $dst
  }
  foreach($chain in $item.chains){
   $node=$a.Frames[$a.GetFrameId($chain.node)];$root=$a.Frames[$a.GetFrameId($chain.root)]
   $mb=Copy-Component $dynamic $node.m_GameObject.instance $p.Cabinet
   $mb.Parser.type.Find('m_Root').Value=Ptr $root
   foreach($pair in @(@('m_Damping','damping'),@('m_Elasticity','elasticity'),@('m_Stiffness','stiffness'),@('m_Inert','inertia'),@('m_Radius','radius'))){$mb.Parser.type.Find($pair[0]).Value=[single]$chain.($pair[1])}
   foreach($field in @('m_Colliders','m_Exclusions','m_notRolls')){try{$arr=$mb.Parser.type.Find($field).Members[0];$arr.Value=[UnityPlugin.UType[]]@()}catch{}}
   foreach($field in @('m_DampingDistrib','m_ElasticityDistrib','m_StiffnessDistrib','m_InertDistrib','m_RadiusDistrib')){try{$arr=$mb.Parser.type.Find($field).Find('m_Curve').Members[0];foreach($point in $arr.Value){$point.Find('value').Value=[single]1}}catch{}}
   foreach($field in @('m_Gravity','m_Force')){try{$v=$mb.Parser.type.Find($field);foreach($axis in @('x','y','z')){$v.Find($axis).Value=[single]0}}catch{}}
   $mb.Parser.type.Find('m_EndLength').Value=[single]0
  }
  $renderers=@($a.Meshes|Where-Object {
   if($kind -eq 'body'){$_.m_GameObject.instance.m_Name -eq 'o_body_a'}
   elseif($kind -eq 'face'){$_.m_GameObject.instance.m_Name -eq 'cf_O_face'}
   else{$_.m_Mesh.instance.m_Name -like ('PMX2KK_'+$kind+'*')}
  })
  foreach($renderer in $renderers){
   $bones=@($item.bones|ForEach-Object {$id=$a.GetFrameId($_);if($id -lt 0){throw ('Missing bone '+$_)};,$a.Frames[$id]})
   [NativeAssetWriter51]::Write($renderer,[UnityPlugin.Transform[]]$bones,$item.file,('PM51_'+$kind+'_'+$spec.key))
   if($kind -eq 'face'){
    for($i=0;$i -lt $renderer.m_Materials.Count;$i++){if(-not $item.textures[$i]){continue};$tex=$p.AddTexture([SB3Utility.Plugins]::ImportTexture($item.textures[$i]),$false,$false);$tex.m_Name='PM51_face_'+$i
     foreach($slot in $renderer.m_Materials[$i].instance.m_SavedProperties.m_TexEnvs){if($slot.Key.name -eq '_MainTex'){$slot.Value.m_Texture=New-Object 'UnityPlugin.PPtr[UnityPlugin.Texture2D]' -ArgumentList @(,$tex)}}
    }
   }
  }
  if($renderers.Count -eq 0){throw ('No renderer '+$kind+$suffix)}
  $go=$va.m_GameObject.instance
  $p.Cabinet.Bundle.AddComponent($go.m_Name,$go,(New-Object 'System.Collections.Generic.List[UnityPlugin.Component]'))
 }
 $bundle=$p.Cabinet.Bundle;$bundle.m_Name='chara/pmx2kk/'+$spec.key+'/'+$kind+'.unity3d';$bundle.m_AssetBundleName=$bundle.m_Name
 $output=Join-Path $spec.bundle ($kind+'.unity3d')
 Write-Bundle $p $output ('CAB-'+[guid]::NewGuid().ToString('N'))
 'BUILT '+$kind
}
$hairParser.Dispose();$implantParser.Dispose()
