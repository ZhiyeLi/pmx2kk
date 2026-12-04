using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using BepInEx;
using UnityEngine;
[BepInPlugin("local.pmx2kk.environment", "PMX2KK environment capture", "0.4.10")]
[BepInProcess("Koikatu.exe")][BepInProcess("KoikatsuSunshine.exe")][BepInProcess("CharaStudio.exe")]
public class CalibrationProbe046:BaseUnityPlugin {
 string root; bool started; DateTime deadline;
 void Awake(){root=Environment.GetEnvironmentVariable("PMX2KK_SETUP_OUTPUT");deadline=DateTime.UtcNow.AddMinutes(5);if(String.IsNullOrEmpty(root)){enabled=false;return;}Directory.CreateDirectory(root);Application.runInBackground=true;QualitySettings.vSyncCount=0;Application.targetFrameRate=60;}
 void Update(){if(started)return;var title=FindObjectOfType<TitleScene>();if(title!=null){started=true;StartCoroutine(Guard(Run(title)));}else if(FindObjectOfType<Studio.Studio>()!=null && FindObjectOfType<Studio.Info>()!=null && FindObjectOfType<Studio.Info>().isLoadList && FindObjectOfType<Studio.Studio>().cameraCtrl!=null){started=true;StartCoroutine(Guard(Run(null)));}else if(DateTime.UtcNow>deadline){started=true;File.WriteAllText(Path.Combine(root,"error.txt"),"Title screen initialization timed out");Application.Quit();}}
 IEnumerator Guard(IEnumerator source){while(true){object value;try{if(!source.MoveNext())break;value=source.Current;}catch(Exception e){File.WriteAllText(Path.Combine(root,"error.txt"),e.ToString());Application.Quit();yield break;}yield return value;}}
 IEnumerator Frames(int n){for(int i=0;i<n;i++)yield return new WaitForEndOfFrame();}
 void Progress(string text){File.WriteAllText(Path.Combine(root,"progress.txt"),text);}
 IEnumerator Run(TitleScene title){
  ChaControl cc;
  if(title!=null){
   Progress("Creating native base card");yield return new WaitForSeconds(2);title.OnCustomFemale();
   var end=DateTime.UtcNow.AddMinutes(3);while(!KKAPI.Maker.MakerAPI.InsideAndLoaded){if(DateTime.UtcNow>end)throw new Exception("Maker initialization timed out");yield return null;}
   cc=KKAPI.Maker.MakerAPI.GetCharacterControl();
   for(int i=0;i<cc.fileBody.shapeValueBody.Length;i++)cc.SetShapeBodyValue(i,.5f);
   for(int i=0;i<cc.fileFace.shapeValueFace.Length;i++)cc.SetShapeFaceValue(i,.5f);
   yield return Frames(30);
   var png=new Texture2D(2,2,TextureFormat.RGB24,false);png.SetPixels(new[]{Color.gray,Color.gray,Color.gray,Color.gray});png.Apply();cc.chaFile.pngData=png.EncodeToPNG();Destroy(png);
   cc.AssignCoordinate((ChaFileDefine.CoordinateType)0);using(var f=File.Create(Path.Combine(root,"base-female.png")))if(!cc.chaFile.SaveCharaFile(f,true))throw new Exception("Cannot save base card");
   Progress("Base card ready");Application.Quit();yield break;
  }
  if(FindObjectOfType<Studio.Studio>().dicObjectCtrl.Count!=0)throw new Exception("Calibration requires an empty private studio");
  var owned=Studio.AddObjectFemale.Add(Path.Combine(root,"base-female.png"));yield return new WaitForSeconds(5);cc=owned.charInfo;
  owned.LoadAnime(0,0,0,0);owned.ChangeBlink(false);owned.ChangeEyesOpen(1);owned.ChangeMouthOpen(0);cc.ChangeLookEyesPtn(0);cc.ChangeLookNeckPtn(0);
  var bodyController=cc.GetComponent<KKABMX.Core.BoneController>();if(bodyController==null)throw new Exception("ABMX not loaded");bodyController.NeedsBaselineUpdate=true;
  yield return Frames(60);
  FreezePhysics(cc);
  var baseline=Path.Combine(root,"body-baseline");var dense=Path.Combine(root,"body-response");var face=Path.Combine(root,"face-rig");var mouth=Path.Combine(root,"mouth");
  foreach(var dir in new[]{baseline,dense,face,mouth})Directory.CreateDirectory(dir);
  DumpBody034(cc,baseline,"base");DumpBody034(cc,dense,"base");DumpRig(cc,Path.Combine(face,"base.rig"));DumpNativeMouth034(cc,mouth);
  yield return Frames(30);DumpBody034(cc,baseline,"repeat");
  File.WriteAllText(Path.Combine(root,"physics-policy.json"),"{\"policy\":\"native-rest-before-each-sample\",\"dynamicBone\":"+cc.GetComponentsInChildren<DynamicBone>(true).Length+",\"dynamicBoneVer01\":"+cc.GetComponentsInChildren<DynamicBone_Ver01>(true).Length+",\"dynamicBoneVer02\":"+cc.GetComponentsInChildren<DynamicBone_Ver02>(true).Length+"}");
  File.WriteAllText(Path.Combine(dense,"sample-levels.json"),"[0,0.25,0.75,1]");
  for(int i=0;i<cc.fileBody.shapeValueBody.Length;i++){
   var levels=new[]{0f,.25f,.75f,1f};
   for(int j=0;j<levels.Length;j++){Progress("Measuring body "+(i+1)+"/"+cc.fileBody.shapeValueBody.Length+" sample "+(j+1)+"/4");cc.SetShapeBodyValue(i,levels[j]);bodyController.NeedsBaselineUpdate=true;yield return Frames(15);DumpBody034(cc,dense,"native-"+i+"-"+j);if(j==1||j==2)DumpBody034(cc,baseline,"native-"+i+"-"+(j-1));}
   cc.SetShapeBodyValue(i,.5f);bodyController.NeedsBaselineUpdate=true;yield return Frames(15);
  }
  DumpBody034(cc,baseline,"restored");File.WriteAllText(Path.Combine(root,"complete.txt"),"native measurements complete");Progress("Native measurements complete");Application.Quit();
 }
 void FreezePhysics(ChaControl cc){
  // Ver02 drives native breast/body physics and is not a DynamicBone subclass.
  // Read native rest/reference transforms after the current slider has settled;
  // merely disabling once would retain the first sample's rest transform.
  foreach(var p in cc.GetComponentsInChildren<MonoBehaviour>(true)){
   if(!(p is DynamicBone)&&!(p is DynamicBone_Ver01)&&!(p is DynamicBone_Ver02))continue;
   p.enabled=false;
   var reset=p.GetType().GetMethod("InitTransforms",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);
   if(reset==null)throw new Exception("Missing native physics rest method: "+p.GetType().FullName);
   reset.Invoke(p,null);
  }
 }
 [Serializable] public class Bone { public string name,parent; public Vector3 position,localPosition,localScale; public Quaternion localRotation; public Matrix4x4 matrix; }
 [Serializable] public class State { public Bone[] bones; public float[] body,face; public string card; }
 string F(float v){return v.ToString("R",System.Globalization.CultureInfo.InvariantCulture);}
 string Floats(float[] v){return "["+String.Join(",",v.Select(F).ToArray())+"]";}
 string Vec(Vector3 v){return Floats(new[]{v.x,v.y,v.z});}
 string BoneJson(Bone b){return "{\"name\":\""+b.name+"\",\"parent\":\""+b.parent+"\",\"position\":"+Vec(b.position)+",\"localPosition\":"+Vec(b.localPosition)+",\"localScale\":"+Vec(b.localScale)+",\"rotation\":"+Floats(new[]{b.localRotation.x,b.localRotation.y,b.localRotation.z,b.localRotation.w})+",\"matrix\":"+Floats(Enumerable.Range(0,16).Select(i=>b.matrix[i/4,i%4]).ToArray())+"}";}
 Transform Anchor(ChaControl cc){var t=cc.objHead.transform;while(t.parent!=null && t.name!="cf_s_head")t=t.parent;return t.name=="cf_s_head"?t:cc.objHead.transform;}
 void MatrixOut(BinaryWriter w,Matrix4x4 m){for(int i=0;i<16;i++)w.Write(m[i/4,i%4]);}
 void VectorOut(BinaryWriter w,Vector3 v){w.Write(v.x);w.Write(v.y);w.Write(v.z);}
 void DumpRig(ChaControl cc,string path){
  var anchor=Anchor(cc);var transforms=anchor.GetComponentsInChildren<Transform>(true).Distinct().ToArray();
  using(var w=new BinaryWriter(File.Create(Path.ChangeExtension(path,".rig")))){
   w.Write(20261128);w.Write(transforms.Length);
   foreach(var t in transforms){w.Write(t.name);w.Write(Array.IndexOf(transforms,t.parent));VectorOut(w,t==anchor?Vector3.zero:t.localPosition);VectorOut(w,t==anchor?Vector3.zero:t.localEulerAngles);VectorOut(w,t==anchor?Vector3.one:t.localScale);MatrixOut(w,anchor.worldToLocalMatrix*t.localToWorldMatrix);}
  }
 }
 void EyeTexture(Material mat,string name,string path){
  if(!mat.HasProperty(name))return;var source=mat.GetTexture(name);if(source==null)return;
  var rt=RenderTexture.GetTemporary(source.width,source.height,0);var old=RenderTexture.active;Graphics.Blit(source,rt);RenderTexture.active=rt;
  var tex=new Texture2D(source.width,source.height,TextureFormat.RGBA32,false);tex.ReadPixels(new Rect(0,0,source.width,source.height),0,0);tex.Apply();File.WriteAllBytes(path,tex.EncodeToPNG());RenderTexture.active=old;RenderTexture.ReleaseTemporary(rt);Destroy(tex);
 }
 void DumpBodyState(ChaControl cc,string path){
  var bones=cc.objBodyBone.GetComponentsInChildren<Transform>(true).Select(t=>new Bone{name=t.name,parent=t.parent==null?null:t.parent.name,position=cc.transform.InverseTransformPoint(t.position),localPosition=t.localPosition,localRotation=t.localRotation,localScale=t.localScale,matrix=cc.transform.worldToLocalMatrix*t.localToWorldMatrix}).ToArray();
  File.WriteAllText(path,"{\"bones\":["+String.Join(",",bones.Select(BoneJson).ToArray())+"],\"body\":"+Floats(cc.fileBody.shapeValueBody)+"}");
 }
 Vector3[] BodyPoints(ChaControl cc,SkinnedMeshRenderer r,out Vector3[] authored){
  var mesh=r.sharedMesh;authored=mesh.vertices;var dv=new Vector3[authored.Length];var dn=new Vector3[authored.Length];var dt=new Vector3[authored.Length];
  for(int s=0;s<mesh.blendShapeCount;s++){float w=r.GetBlendShapeWeight(s);if(Mathf.Abs(w)<.00001f)continue;int k=mesh.GetBlendShapeFrameCount(s)-1;mesh.GetBlendShapeFrameVertices(s,k,dv,dn,dt);float f=w/mesh.GetBlendShapeFrameWeight(s,k);for(int i=0;i<authored.Length;i++)authored[i]+=dv[i]*f;}
  var matrix=r.bones.Select((b,i)=>cc.transform.worldToLocalMatrix*b.localToWorldMatrix*mesh.bindposes[i]).ToArray();var weights=mesh.boneWeights;var result=new Vector3[authored.Length];
  for(int i=0;i<result.Length;i++){var w=weights[i];var v=authored[i];result[i]=matrix[w.boneIndex0].MultiplyPoint3x4(v)*w.weight0+matrix[w.boneIndex1].MultiplyPoint3x4(v)*w.weight1+matrix[w.boneIndex2].MultiplyPoint3x4(v)*w.weight2+matrix[w.boneIndex3].MultiplyPoint3x4(v)*w.weight3;}return result;
 }
 void DumpBody034(ChaControl cc,string dir,string label){
  FreezePhysics(cc);
  var candidates=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(x=>x.name=="o_body_a").ToArray();if(candidates.Length!=1)throw new Exception("Expected unique native body mesh");var r=candidates[0];Vector3[] authored;var points=BodyPoints(cc,r,out authored);var mesh=r.sharedMesh;
  DumpBodyState(cc,Path.Combine(dir,label+".json"));
  using(var w=new BinaryWriter(File.Create(Path.Combine(dir,label+".body")))){
   w.Write(20261134);w.Write(points.Length);foreach(var v in points)VectorOut(w,v);w.Write(mesh.triangles.Length);foreach(var i in mesh.triangles)w.Write(i);foreach(var v in authored)VectorOut(w,v);
   w.Write(r.bones.Length);for(int i=0;i<r.bones.Length;i++){w.Write(r.bones[i].name);MatrixOut(w,mesh.bindposes[i]);}
   foreach(var bw in mesh.boneWeights){w.Write(bw.boneIndex0);w.Write(bw.boneIndex1);w.Write(bw.boneIndex2);w.Write(bw.boneIndex3);w.Write(bw.weight0);w.Write(bw.weight1);w.Write(bw.weight2);w.Write(bw.weight3);}
  }
 }
 void DumpNativeMouth034(ChaControl cc,string dir){
  var renderers=cc.objHead.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.name=="cf_O_face"||r.name=="o_tang").OrderBy(r=>r.name).ToArray();if(renderers.Length!=2)throw new Exception("Native mouth renderers unavailable");
  using(var writer=new BinaryWriter(File.Create(Path.Combine(dir,"native-mouth.bin")))){writer.Write(20261135);writer.Write(renderers.Length);
   foreach(var r in renderers){var m=r.sharedMesh;var old=Enumerable.Range(0,m.blendShapeCount).Select(i=>r.GetBlendShapeWeight(i)).ToArray();for(int i=0;i<m.blendShapeCount;i++)r.SetBlendShapeWeight(i,0);Vector3[] authored;var transform=Anchor(cc).worldToLocalMatrix*cc.transform.localToWorldMatrix;var basis=BodyPoints(cc,r,out authored).Select(v=>transform.MultiplyPoint3x4(v)).ToArray();
    writer.Write(r.name);writer.Write(basis.Length);writer.Write(m.triangles.Length);writer.Write(m.blendShapeCount);foreach(var v in basis)VectorOut(writer,v);foreach(var uv in m.uv){writer.Write(uv.x);writer.Write(uv.y);}foreach(var i in m.triangles)writer.Write(i);
    for(int s=0;s<m.blendShapeCount;s++){r.SetBlendShapeWeight(s,100);var points=BodyPoints(cc,r,out authored).Select(v=>transform.MultiplyPoint3x4(v)).ToArray();writer.Write(m.GetBlendShapeName(s));for(int i=0;i<points.Length;i++)VectorOut(writer,points[i]-basis[i]);r.SetBlendShapeWeight(s,0);}
    for(int i=0;i<m.blendShapeCount;i++)r.SetBlendShapeWeight(i,old[i]);EyeTexture(r.sharedMaterial,"_MainTex",Path.Combine(dir,r.name+".png"));
   }
  }
 }
}
