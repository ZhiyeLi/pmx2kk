param([Parameter(Mandatory=$true)][string]$Recipe)
$ErrorActionPreference='Stop'
trap { $_.Exception.ToString();exit 1 }
$r=Get-Content -LiteralPath $Recipe -Raw -Encoding UTF8|ConvertFrom-Json
$job=Join-Path $r.output $r.identity.key
$spec=Get-Content -LiteralPath (Join-Path $job 'source-head-build.json') -Raw -Encoding UTF8|ConvertFrom-Json
$fit=Get-Content -LiteralPath (Join-Path $job 'fit.json') -Raw -Encoding UTF8|ConvertFrom-Json
if(-not ('UnityPlugin.UnityParser' -as [type])){. (Join-Path $PSScriptRoot 'runtime.ps1') -Sb3 $r.sb3}
$p=New-Object UnityPlugin.UnityParser (Join-Path $fit.cache 'head/original.unity3d')
$e=New-Object UnityPlugin.Unity3dEditor ($p,$false);$names=$e.GetAssetNames($false);$p.InitTextures()
$va=Open-Prefab $p $e $names 'p_cf_head_00';$anim=New-Object UnityPlugin.AnimatorEditor $va
$go=$va.m_GameObject.instance;$key=$r.identity.key;$go.m_Name='p_'+$key+'_face'
$shader=New-Object UnityPlugin.UnityParser (Join-Path $job 'shader-template.unity3d');$se=New-Object UnityPlugin.Unity3dEditor ($shader,$false);$null=$se.GetAssetNames($false)
$baseInfo=@($shader.Cabinet.Components|Where-Object {$_.classID2 -eq [UnityPlugin.UnityClassID]::Material})[0];$baseMat=$shader.Cabinet.LoadComponent($baseInfo.pathID)
foreach($m in $spec.materials){
 $tex=$p.AddTexture([SB3Utility.Plugins]::ImportTexture($m.path),$false,$false);$tex.m_Name=$m.name
 $mat=New-Object UnityPlugin.Material $p.Cabinet;$baseMat.CopyTo($mat,$false);$mat.m_Name=$m.name
 foreach($slot in $mat.m_SavedProperties.m_TexEnvs){$t=$null;if($slot.Key.name -eq '_MainTex'){$t=$tex};$slot.Value.m_Texture=New-Object 'UnityPlugin.PPtr[UnityPlugin.Texture2D]' -ArgumentList @($t)}
 $anim.Materials.Add($mat);$mi=$anim.Materials.Count-1
 foreach($prop in @('_Color','_ShadowColor')){$anim.SetMaterialColour($mi,$prop,@(1.0,1.0,1.0,1.0))}
 foreach($pair in @(@('_rimV',0),@('_linewidth',0),@('_LineWidthS',0),@('_linetexon',0),@('_outline',0),@('_SpecularPower',0),@('_ambientshadowOFF',1))){$anim.SetMaterialValue($mi,$pair[0],[double]$pair[1])}
 foreach($keyword in @('_OUTLINE_ON','_LINETEXON_ON','_DETAILRLINER_ON')){$null=$mat.m_ShaderKeywords.Remove($keyword)}
}
$imported=[SB3Utility.Plugins]::ImportFbx((Join-Path $job 'face.fbx'),$false,$true,$false);$ws=New-Object SB3Utility.ImportedEditor $imported
foreach($side in @('L','R')){$null=$anim.CreateFrame(('EyeTarget'+$side),$anim.GetFrameId(('cf_J_Eye_tx_'+$side)))}
foreach($name in $spec.skin.bindings.PSObject.Properties.Name){$null=$anim.CreateFrame($name,$anim.GetFrameId('cf_J_N_FaceRoot'))}
$fid=$anim.GetFrameId('cf_O_face');Reset-MeshFrame $anim.Frames[$fid]
$id=$anim.ReplaceMeshRenderer($ws.Meshes[0],$fid,$false,'Replace','Replace',$true);$rend=$anim.Meshes[$id];$rend.m_Mesh.instance.m_Name='PMX2KK_SourceHead_036__'+$key;$anim.ComputeBoneMatrices(@($rend))
for($bi=0;$bi -lt $rend.m_Bones.Count;$bi++){
 $bn=$rend.m_Bones[$bi].instance.m_GameObject.instance.m_Name
 if($spec.binds.PSObject.Properties[$bn]){
  $values=$spec.binds.PSObject.Properties[$bn].Value;$matrix=New-Object SlimDX.Matrix
  for($row=0;$row -lt 4;$row++){for($col=0;$col -lt 4;$col++){$field='M'+($row+1)+($col+1);$matrix.$field=[single]$values[$row][$col]}}
  $rend.m_Mesh.instance.m_BindPose[$bi]=$matrix
 }
 'SOURCE_BONE '+$bi+' '+$bn
}
$shape=$rend.m_Mesh.instance.m_Shapes;$old=@($shape.channels)
$brow=@($anim.Meshes|Where-Object {$_.m_GameObject.instance.m_Name -eq 'cf_O_mayuge'})[0];$old+=@($brow.m_Mesh.instance.m_Shapes.channels)
$shape.vertices.Clear();$shape.shapes.Clear();$shape.channels.Clear();$shape.fullWeights.Clear()
foreach($m in $ws.Morphs){$anim.CreateMorph($m,$id,$m.Name,$false,0.00000000000001,0.0001)|Out-Null}
$channels=@($shape.channels);$shape.channels.Clear()
if($old.Count -ne $spec.shapes.Count){throw 'Unexpected source expression count'}
for($i=0;$i -lt $old.Count;$i++){if($old[$i].name -ne $spec.shapes[$i]){throw 'Native expression interface changed; recalibrate'}}
for($i=0;$i -lt $old.Count;$i++){
 $name=('p{0:d3}' -f $i);$match=@($channels|Where-Object {$_.name -eq $name -or $_.name.EndsWith('.'+$name)})
 if($match.Count -ne 1){throw ('Missing imported channel '+$name)}
 $ch=$match[0];$ch.name=$old[$i].name;$ch.nameHash=$old[$i].nameHash;$shape.channels.Add($ch)
}
# Keep native references valid but remove their triangles to prevent duplicate eyes,
# brows, tongue, teeth, and tears from being re-enabled by native visibility code.
foreach($mesh in $anim.Meshes){if($mesh -ne $rend){
 # Zero-length index buffers can leave native render passes drawing stale or
 # non-indexed vertices. Keep a valid buffer with only degenerate triangles.
 $mesh.m_Mesh.instance.m_IndexBuffer=New-Object byte[] $mesh.m_Mesh.instance.m_IndexBuffer.Length
 $mesh.m_Enabled=$false
}}
foreach($comp in @($go.m_Component)){
 $mb=$p.Cabinet.LoadComponent($comp.Value.m_PathID)
 if($mb -isnot [UnityPlugin.MonoBehaviour] -or $mb.m_MonoScript.instance.m_ClassName -ne 'FaceBlendShape'){continue}
 foreach($field in @('EyeLookUpCorrect','EyeLookDownCorrect','EyeLookSideCorrect')){$mb.Parser.type.Find($field).Value=[single]0}
 $target=$mb.Parser.type.Find('EyebrowCtrl').Find('FBSTarget').Members[0].Value[0]
 $faceTarget=$mb.Parser.type.Find('EyesCtrl').Find('FBSTarget').Members[0].Value[0]
 $target.Find('ObjTarget').Value=$faceTarget.Find('ObjTarget').Value
 foreach($ptn in $target.Find('PtnSet').Members[0].Value){foreach($side in @('Open','Close')){$ptn.Find($side).Value=[int]($ptn.Find($side).Value+81)}}
}
$bundle=$p.Cabinet.Bundle;$bundle.m_Name='chara/pmx2kk/'+$key+'/face.unity3d';$bundle.m_AssetBundleName=$bundle.m_Name
$bundle.AddComponent($go.m_Name,$go,(New-Object 'System.Collections.Generic.List[UnityPlugin.Component]'))
$config=New-Object UnityPlugin.TextAsset $p.Cabinet
$config.m_PathName='';$config.m_Name='pmx2kk_runtime036';$config.m_Script=[IO.File]::ReadAllText((Join-Path $job 'runtime036.json'),[Text.Encoding]::UTF8)
$bundle.AddComponent($config.m_Name,$config,(New-Object 'System.Collections.Generic.List[UnityPlugin.Component]'))
foreach($item in @(@('face_albedo',$spec.materials[0].path),@('face_albedo_low',$spec.materials[0].path),@('face_color_mask',(Join-Path $job 'face-color-mask.png')),@('face_color_mask_low',(Join-Path $job 'face-color-mask.png')))){
 $tex=$p.AddTexture([SB3Utility.Plugins]::ImportTexture($item[1]),$false,$false);$tex.m_Name=$item[0];$bundle.AddComponent($tex.m_Name,$tex,(New-Object 'System.Collections.Generic.List[UnityPlugin.Component]'))
}
foreach($side in @('L','R')){
 $tex=$p.AddTexture([SB3Utility.Plugins]::ImportTexture((Join-Path $job ('iris-'+$side+'.png'))),$false,$false);$tex.m_Name='iris_'+$side;$bundle.AddComponent($tex.m_Name,$tex,(New-Object 'System.Collections.Generic.List[UnityPlugin.Component]'))
}
$cab=$fit.cabs.face
Write-Bundle $p (Join-Path $job ('package/abdata/'+$bundle.m_Name)) $cab
$shader.Dispose()
'BUILT_SOURCE_HEAD '+$key+' shapes='+$old.Count

