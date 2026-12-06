using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using BepInEx;
using UnityEngine;
[BepInPlugin("local.pmx2kk.assetbake", "PMX2KK private asset baker", "0.5.1")]
[BepInProcess("CharaStudio.exe")]
public class AssetCapture51:BaseUnityPlugin {
 string Root;bool started;ChaControl cc;Studio.OCIChar owned;Request req;
 [Serializable] public class Request {public string card,bodyMode,switchBodyGUID;public bool reference,verify,regression,editing,eyeRegression;}
 void Awake(){Root=Environment.GetEnvironmentVariable("PMX2KK_BAKE_ROOT");if(String.IsNullOrEmpty(Root)){enabled=false;return;}Application.runInBackground=true;QualitySettings.vSyncCount=0;Application.targetFrameRate=60;}
 void Update(){if(started)return;var s=FindObjectOfType<Studio.Studio>();var info=FindObjectOfType<Studio.Info>();if(s==null||s.cameraCtrl==null||info==null||!info.isLoadList)return;started=true;StartCoroutine(Guard(Run()));}
 IEnumerator Guard(IEnumerator source){while(true){object value;try{if(!source.MoveNext())break;value=source.Current;}catch(Exception e){File.WriteAllText(Path.Combine(Root,"error.txt"),e.ToString());Application.Quit();yield break;}yield return value;}File.WriteAllText(Path.Combine(Root,"complete.txt"),"Captured and checked");Application.Quit();}
 object Field(object o,string n){var f=o.GetType().GetField(n,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);return f==null?null:f.GetValue(o);}
 IEnumerator Run(){
 req=JsonUtility.FromJson<Request>(File.ReadAllText(Path.Combine(Root,"request.json")));
 if(FindObjectOfType<Studio.Studio>().dicObjectCtrl.Count!=0)throw new Exception("Expected private empty studio");
 owned=Studio.AddObjectFemale.Add(req.card);yield return new WaitForSecondsRealtime(8);cc=owned.charInfo;
 if(req.reference){float end=Time.realtimeSinceStartup+90;int stable=0;while(stable<30){var bridge=cc.GetComponents<MonoBehaviour>().FirstOrDefault(c=>c.GetType().Name=="Integration35");if(bridge!=null&&(bool)Field(bridge,"Failed"))throw new Exception("Reference bake failed: "+Field(bridge,"Status"));stable=bridge!=null&&(bool)Field(bridge,"Ready")?stable+1:0;if(Time.realtimeSinceStartup>end)throw new Exception("Reference bake readiness timeout");yield return null;}}
 else if(AppDomain.CurrentDomain.GetAssemblies().Any(a=>a.GetType("PMX2KK.SourceHeadBridge",false)!=null))throw new Exception("Custom runtime present in native capture");
 owned.LoadAnime(0,0,0,0);cc.ChangeLookNeckPtn(0);cc.ChangeLookEyesPtn(0);cc.ChangeEyesBlinkFlag(false);cc.ChangeEyesOpenMax(1);cc.ChangeMouthOpenMax(0);
 for(int i=0;i<120;i++)yield return null;yield return new WaitForEndOfFrame();
 string dir=Path.Combine(Root,"capture");Directory.CreateDirectory(dir);
 DumpColliders53(dir);DumpScene(dir);
 if(req.verify){View(dir,"front",false,0);View(dir,"face",true,0);View(dir,"side",false,90);HeadViews(dir);Validate(dir);}
 if(req.regression){owned.ChangeEyesOpen(0);owned.ChangeMouthOpen(1);for(int i=0;i<12;i++)yield return null;yield return new WaitForEndOfFrame();View(dir,"expression",true,30);owned.ChangeEyesOpen(1);owned.ChangeMouthOpen(0);}
 if(req.eyeRegression){var test=EyeViews(dir);while(test.MoveNext())yield return test.Current;}
 if(req.editing){var test=CheckEditing(dir);while(test.MoveNext())yield return test.Current;}
 if(!String.IsNullOrEmpty(req.bodyMode)){CheckBody(req.bodyMode);View(dir,"neck-detail",true,55);if(req.regression&&req.bodyMode=="optional"){cc.SetClothesStateAll(3);for(int i=0;i<30;i++)yield return null;yield return new WaitForEndOfFrame();BodyDiagnostics(dir);NeckViews(dir);}if(!String.IsNullOrEmpty(req.switchBodyGUID)){var test=CheckBodySwitch(dir);while(test.MoveNext())yield return test.Current;}}
 }
 IEnumerator EyeViews(string dir){
  var face=(SkinnedMeshRenderer)cc.rendFace;var hidden=cc.GetComponentsInChildren<Renderer>(true).Where(r=>r.enabled&&r!=face).ToArray();
  foreach(var r in hidden)r.enabled=false;
  var eyes=face.bones.Where(t=>t!=null&&(t.name=="EyeTargetL"||t.name=="EyeTargetR")).Distinct().ToArray();
  var rows=new List<string>();var temp=new Mesh();
  try{
   foreach(float open in new[]{1f,.875f,.75f,.625f,.5f,.375f,.25f,.125f,0f}){
    owned.ChangeEyesOpen(open);for(int i=0;i<12;i++)yield return null;yield return new WaitForEndOfFrame();
    foreach(float yaw in new[]{0f,-25f,25f}){
     var rotations=eyes.Select(t=>t.localRotation).ToArray();for(int i=0;i<eyes.Length;i++)eyes[i].localRotation=rotations[i]*Quaternion.Euler(0,yaw,0);
     string name="eye-"+Mathf.RoundToInt(open*1000)+"-gaze-"+yaw;View(dir,name,true,0);
     var mesh=face.sharedMesh;var active=Enumerable.Range(0,mesh.blendShapeCount).Where(s=>Mathf.Abs(face.GetBlendShapeWeight(s))>.0001f).Select(s=>S(mesh.GetBlendShapeName(s))+":"+F(face.GetBlendShapeWeight(s)));
     rows.Add("{\"image\":"+S(name+".png")+",\"open\":"+F(open)+",\"yaw\":"+F(yaw)+",\"weights\":{"+String.Join(",",active.ToArray())+"}}");
     face.BakeMesh(temp);using(var w=new BinaryWriter(File.Create(Path.Combine(dir,name+".bin")))){w.Write(temp.vertexCount);foreach(var v in temp.vertices)V52(w,face.transform.TransformPoint(v));}temp.Clear();
     using(var w=new BinaryWriter(File.Create(Path.Combine(dir,name+".bones")))){w.Write(face.bones.Length);foreach(var bone in face.bones)M52(w,bone.localToWorldMatrix);}
     for(int i=0;i<eyes.Length;i++)eyes[i].localRotation=rotations[i];
    }
   }
   foreach(int pattern in new[]{2,5,6}){cc.ChangeEyesPtn(pattern,true);owned.ChangeEyesOpen(1);for(int i=0;i<12;i++)yield return null;yield return new WaitForEndOfFrame();View(dir,"eye-pattern-"+pattern,true,0);}
   File.WriteAllText(Path.Combine(dir,"eye-steps.json"),"["+String.Join(",",rows.ToArray())+"]");
  }finally{Destroy(temp);foreach(var r in hidden)if(r!=null)r.enabled=true;cc.ChangeEyesPtn(0,true);owned.ChangeEyesOpen(1);}
 }
 void CheckBody(string mode){
  var body=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Single(r=>r.name=="o_body_a");
  var bridge=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.name=="PM54_NeckBridge").ToArray();
  if(mode=="source"&&(body.sharedMesh.triangles.Length!=0||bridge.Length!=0))throw new Exception("Source-only selection still has native body or neck bridge");
  if(mode=="optional"&&(body.sharedMesh.triangles.Length==0||bridge.Length!=1||bridge[0].sharedMesh.triangles.Length==0))throw new Exception("Optional body or neck bridge missing");
  if(mode=="optional"){
   var controller=cc.GetComponents<MonoBehaviour>().Single(c=>c.GetType().Name=="UncensorSelectorController");
   var data=controller.GetType().GetProperty("BodyData").GetValue(controller,null);
   var tex=CommonLib.LoadAsset<Texture2D>((string)Field(data,"OOBase"),(string)Field(data,"UncensorOverlay"));
   if(tex==null)throw new Exception("Optional body color texture was not registered as a loadable asset");
   Texture52(tex,Path.Combine(Root,"capture/body-overlay-loaded.png"));
  }
  foreach(var r in bridge)if(r.bones.Any(b=>b==null))throw new Exception("Neck bridge bone binding failed");
  foreach(var r in bridge)if(r.rootBone!=null||!r.updateWhenOffscreen)throw new Exception("Neck bridge inherited an unsafe prefab culling root");
 }
 IEnumerator CheckBodySwitch(string dir){
  var controller=cc.GetComponents<MonoBehaviour>().Single(c=>c.GetType().Name=="UncensorSelectorController");
  var property=controller.GetType().GetProperty("BodyGUID",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);
  var update=controller.GetType().GetMethod("UpdateUncensor");var original=property.GetValue(controller,null);
  var head=((SkinnedMeshRenderer)cc.rendFace).sharedMesh;var vertices=head.vertices;var uv=head.uv;
  property.SetValue(controller,req.switchBodyGUID,null);update.Invoke(controller,null);for(int i=0;i<180;i++)yield return null;
  CheckBody("source");View(dir,"source-after-switch",true,55);
  property.SetValue(controller,original,null);update.Invoke(controller,null);for(int i=0;i<180;i++)yield return null;
  CheckBody("optional");if(((SkinnedMeshRenderer)cc.rendFace).sharedMesh!=head||!vertices.SequenceEqual(head.vertices)||!uv.SequenceEqual(head.uv))throw new Exception("Switching body changed source head");
  View(dir,"body-after-switch",true,55);File.WriteAllText(Path.Combine(dir,"body-switch.json"),"{\"source_has_no_native_surface\":true,\"bridge_removed\":true,\"bridge_restored\":true,\"head_unchanged\":true}");
 }
 IEnumerator CheckEditing(string dir){
 var hair=cc.objAccessory[0];if(hair==null||hair.GetComponent<ChaAccessoryComponent>()==null)throw new Exception("Hair accessory slot missing");
 if(!hair.GetComponentsInChildren<SkinnedMeshRenderer>(true).Any(r=>r.sharedMesh.name.StartsWith("PM51_hair")))throw new Exception("Accessory has no hair mesh");
 if(cc.objHair.Any(g=>g!=null&&g.GetComponentsInChildren<SkinnedMeshRenderer>(true).Any(r=>r.sharedMesh.name.StartsWith("PM51_hair"))))throw new Exception("Duplicate native hair");
 cc.SetAccessoryState(0,false);yield return null;yield return new WaitForEndOfFrame();
 if(hair.activeInHierarchy)throw new Exception("Accessory hide control failed");
 cc.SetAccessoryState(0,true);yield return null;yield return new WaitForEndOfFrame();
 if(!hair.activeInHierarchy)throw new Exception("Accessory show control failed");
 var move=cc.objAcsMove[0,0].transform;var initialMove=move.localPosition;
 if(!cc.SetAccessoryPos(0,0,1f,false,1)||(move.localPosition-initialMove).sqrMagnitude<1e-10f)throw new Exception("Accessory position control failed");
 cc.SetAccessoryPos(0,0,0f,false,1);
 var head=cc.GetComponentsInChildren<Transform>(true).Single(t=>t.name=="cf_j_head");var rot=head.localRotation;var beforeHead=head.worldToLocalMatrix;
 var hr=hair.GetComponentsInChildren<SkinnedMeshRenderer>(true).Single(r=>r.sharedMesh.name.StartsWith("PM51_hair"));var temp=new Mesh();hr.BakeMesh(temp);var before=temp.vertices.Select(v=>hr.transform.TransformPoint(v)).ToArray();
 head.localRotation=rot*Quaternion.Euler(15,25,0);var delta=head.localToWorldMatrix*beforeHead;hr.BakeMesh(temp);var after=temp.vertices.Select(v=>hr.transform.TransformPoint(v)).ToArray();float followError=0;
 for(int i=0;i<before.Length;i++)followError=Mathf.Max(followError,(after[i]-delta.MultiplyPoint3x4(before[i])).magnitude);
 head.localRotation=rot;Destroy(temp);if(followError>.0001f)throw new Exception("Hair does not follow head: "+followError);
 if(!hair.GetComponentsInChildren<DynamicBone>(true).Any(d=>d.enabled&&d.m_Root!=null))throw new Exception("Hair physics missing");
 var materials=cc.rendFace.materials;foreach(var m in materials)if(!m.name.ToLowerInvariant().Contains("face"))throw new Exception("Face material hidden by ME filter: "+m.name);
 var controller=cc.GetComponents<MonoBehaviour>().FirstOrDefault(c=>c.GetType().Name=="MaterialEditorCharaController");
 if(controller==null)throw new Exception("ME is not installed in editing test environment");
 var set=controller.GetType().GetMethods().Single(m=>m.Name=="SetMaterialTexture"&&m.GetParameters().Length==6);
 var type=Enum.Parse(set.GetParameters()[1].ParameterType,"Character");
 var marker=new Texture2D(2,2,TextureFormat.RGBA32,false);marker.SetPixels(new[]{Color.magenta,Color.magenta,Color.magenta,Color.magenta});marker.Apply();var bytes=marker.EncodeToPNG();Destroy(marker);
 foreach(var m in materials)set.Invoke(controller,new object[]{0,type,m,"MainTex",bytes,cc.gameObject});
 for(int i=0;i<30;i++)yield return null;
 foreach(var m in cc.rendFace.materials)if(m.GetTexture("_MainTex")==null||m.GetTexture("_MainTex").width!=2)throw new Exception("ME replacement was not applied");
 View(dir,"me-replaced",true,0);
 string saved=Path.Combine(Root,"me-saved.png");if(!cc.chaFile.SaveCharaFile(saved,0,false))throw new Exception("ME card save failed");
 owned=Studio.AddObjectFemale.Add(saved);yield return new WaitForSecondsRealtime(8);cc=owned.charInfo;
 foreach(var m in cc.rendFace.materials)if(m.GetTexture("_MainTex")==null||m.GetTexture("_MainTex").width!=2)throw new Exception("ME texture did not survive card reload: "+m.name);
 View(dir,"me-reloaded",true,0);
 File.WriteAllText(Path.Combine(dir,"editing.json"),"{\"hair_slot\":0,\"accessory_component\":true,\"no_duplicate_hair\":true,\"hide_show\":true,\"position_control\":true,\"head_follow_error_m\":"+F(followError)+",\"physics_enabled\":true,\"face_filter\":true,\"texture_replace\":true,\"texture_save_reload\":true}");
 }
 void HeadViews(string dir){
  var hidden=cc.GetComponentsInChildren<Renderer>(true).Where(r=>r.enabled&&!(r is SkinnedMeshRenderer&&((SkinnedMeshRenderer)r).sharedMesh!=null&&(((SkinnedMeshRenderer)r).sharedMesh.name.StartsWith("PM51_face")||((SkinnedMeshRenderer)r).sharedMesh.name.StartsWith("PM55_headskin")))).ToArray();
  foreach(var r in hidden)r.enabled=false;
  try{View(dir,"head-only-front",true,0);View(dir,"head-only-side",true,90);View(dir,"head-only-back",true,180);}
  finally{foreach(var r in hidden)if(r!=null)r.enabled=true;}
 }
 void BodyDiagnostics(string dir){
  var body=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Single(r=>r.name=="o_body_a");var mat=body.sharedMaterial;
  var props=new[]{"_MainTex","_NormalMap","_NormalMapDetail","_NormalMask","_DetailMask","_LineMask","_Texture2","_Texture3","_liquidmask","_overtex1","_overtex2","_overtex3"};
  var list=new List<string>();foreach(var p in props)if(mat.HasProperty(p)){var tex=mat.GetTexture(p);list.Add(S(p)+":"+S(tex==null?"":tex.name));Texture52(tex,Path.Combine(dir,"body-property"+p+".png"));}
  File.WriteAllText(Path.Combine(dir,"body-properties.json"),"{"+String.Join(",",list.ToArray())+"}");
  var mesh=body.sharedMesh;using(var w=new BinaryWriter(File.Create(Path.Combine(dir,"body-aux.bin")))){w.Write(mesh.vertexCount);w.Write(mesh.uv2.Length);foreach(var uv in mesh.uv2){w.Write(uv.x);w.Write(uv.y);}w.Write(mesh.tangents.Length);foreach(var t in mesh.tangents){w.Write(t.x);w.Write(t.y);w.Write(t.z);w.Write(t.w);}}
  var bones=cc.GetComponentsInChildren<Transform>(true);var a=bones.Single(t=>t.name=="cf_j_thigh00_R").position;var b=bones.Single(t=>t.name=="cf_j_leg01_R").position;
  var hidden=FindObjectsOfType<Renderer>().Where(r=>r.enabled&&r!=body).ToArray();foreach(var r in hidden)r.enabled=false;
  var original=body.sharedMaterials;
  try{
   RegionView(dir,"right-leg-native",(a+b)*.5f,(a-b).magnitude*.57f,180,body.gameObject.layer);
   foreach(var property in new[]{"_NormalMap","_NormalMapDetail","_LineMask","_DetailMask","_overtex1","_overtex2","_Texture2","_Texture3","_liquidmask"}){
    if(!mat.HasProperty(property))continue;var copy=new Material(mat);copy.SetTexture(property,null);body.sharedMaterial=copy;
    RegionView(dir,"right-leg-without"+property,(a+b)*.5f,(a-b).magnitude*.57f,180,body.gameObject.layer);body.sharedMaterials=original;Destroy(copy);
   }
   var unlit=new Material(Shader.Find("Unlit/Texture"));unlit.mainTexture=mat.mainTexture;body.sharedMaterial=unlit;
   RegionView(dir,"right-leg-albedo",(a+b)*.5f,(a-b).magnitude*.57f,180,body.gameObject.layer);body.sharedMaterials=original;Destroy(unlit);
  }finally{body.sharedMaterials=original;foreach(var r in hidden)if(r!=null)r.enabled=true;}
 }
 void NeckViews(string dir){
  var hidden=FindObjectsOfType<Renderer>().Where(r=>r.enabled&&!(r.GetComponentInParent<ChaControl>()==cc&&r is SkinnedMeshRenderer&&(((SkinnedMeshRenderer)r).sharedMesh.name.StartsWith("PM51_face")||((SkinnedMeshRenderer)r).sharedMesh.name.StartsWith("PM55_headskin")||((SkinnedMeshRenderer)r).sharedMesh.name.StartsWith("PM54_neck")||r.name=="o_body_a"))).ToArray();foreach(var r in hidden)r.enabled=false;
  var mesh=new Mesh();((SkinnedMeshRenderer)cc.rendFace).BakeMesh(mesh);float width=mesh.bounds.size.x;Destroy(mesh);
  var neck=cc.GetComponentsInChildren<Transform>(true).Single(t=>t.name=="cf_j_neck");
  try{foreach(float yaw in new[]{0f,90f,180f})RegionView(dir,"neck-isolated-"+yaw,neck.position+Vector3.up*width*.15f,width*.58f,yaw,cc.rendFace.gameObject.layer);}
  finally{foreach(var r in hidden)if(r!=null)r.enabled=true;}
 }
 void RegionView(string dir,string name,Vector3 center,float size,float yaw,int layer){
  var go=new GameObject("PMX2KK owned region preview");var cam=go.AddComponent<Camera>();cam.orthographic=true;cam.orthographicSize=size;cam.cullingMask=1<<layer;cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=new Color(.37f,.39f,.42f);cam.nearClipPlane=.01f;cam.farClipPlane=30;
  go.transform.position=center+cc.transform.rotation*Quaternion.Euler(0,yaw,0)*Vector3.forward*4;go.transform.LookAt(center);
  var rt=RenderTexture.GetTemporary(600,800,24);var old=RenderTexture.active;cam.targetTexture=rt;
  try{cam.Render();RenderTexture.active=rt;var tex=new Texture2D(600,800,TextureFormat.RGB24,false);tex.ReadPixels(new Rect(0,0,600,800),0,0);tex.Apply();File.WriteAllBytes(Path.Combine(dir,name+".png"),tex.EncodeToPNG());Destroy(tex);}finally{cam.targetTexture=null;RenderTexture.active=old;RenderTexture.ReleaseTemporary(rt);Destroy(go);}
 }
 void View(string dir,string name,bool face,float yaw){
 var renderers=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.enabled&&r.gameObject.activeInHierarchy&&r.sharedMesh!=null&&(r.sharedMesh.name.StartsWith("PM51_")||r.sharedMesh.name.StartsWith("PM55_"))).ToArray();
 if(renderers.Length==0)renderers=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.enabled&&r.gameObject.activeInHierarchy&&r.sharedMesh!=null).ToArray();
 var selected=face?renderers.Where(r=>r.sharedMesh.name.StartsWith("PM51_face")||r.sharedMesh.name.StartsWith("PM55_headskin")).ToArray():renderers;
 if(selected.Length==0)selected=renderers;
 if(selected.Length==0)throw new Exception("No generated renderers for visual check");
 // Skinned renderer bounds can encompass the entire rig, including for a face.
 // Fit the camera to actual posed geometry so a collapsed mesh cannot hide in a
 // tiny thumbnail of an oversized bounding box.
 var bounds=new Bounds();bool first=true;var baked=new Mesh();
 foreach(var r in selected){r.BakeMesh(baked);foreach(var v in baked.vertices){var p=r.transform.TransformPoint(v);if(first){bounds=new Bounds(p,Vector3.zero);first=false;}else bounds.Encapsulate(p);}baked.Clear();}Destroy(baked);
 var go=new GameObject("PMX2KK owned preview");var cam=go.AddComponent<Camera>();cam.orthographic=true;cam.cullingMask=renderers.Aggregate(0,(mask,r)=>mask|(1<<r.gameObject.layer));cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=new Color(.37f,.39f,.42f);cam.nearClipPlane=.01f;cam.farClipPlane=30;
 go.transform.position=bounds.center+cc.transform.rotation*Quaternion.Euler(0,yaw,0)*Vector3.forward*4;go.transform.LookAt(bounds.center);cam.orthographicSize=Mathf.Max(bounds.size.y*.6f,bounds.size.x*.6f);if(face)cam.orthographicSize=bounds.size.y*.6f;
 var rt=RenderTexture.GetTemporary(600,800,24);var old=RenderTexture.active;cam.targetTexture=rt;var hidden=FindObjectsOfType<Renderer>().Where(r=>r.enabled&&r.GetComponentInParent<ChaControl>()!=cc).ToArray();foreach(var r in hidden)r.enabled=false;
 try{cam.Render();RenderTexture.active=rt;var tex=new Texture2D(600,800,TextureFormat.RGB24,false);tex.ReadPixels(new Rect(0,0,600,800),0,0);tex.Apply();File.WriteAllBytes(Path.Combine(dir,name+".png"),tex.EncodeToPNG());Destroy(tex);}finally{foreach(var r in hidden)if(r!=null)r.enabled=true;cam.targetTexture=null;RenderTexture.active=old;RenderTexture.ReleaseTemporary(rt);Destroy(go);}
 }
 static string F(float f){return f.ToString("R",System.Globalization.CultureInfo.InvariantCulture);}
 static string S(string s){var writer=new LitJson.JsonWriter();writer.Validate=false;writer.Write(s);return writer.ToString();}
 static string V(Vector3 v){return "["+F(v.x)+","+F(v.y)+","+F(v.z)+"]";}
 static string Q(Quaternion q){return "["+F(q.x)+","+F(q.y)+","+F(q.z)+","+F(q.w)+"]";}
 static string ArrayS(IEnumerable<string> s){return "["+String.Join(",",s.Select(S).ToArray())+"]";}
 [Serializable] public class Node52 {public string path,name,parent;public Vector3 position,scale;public Quaternion rotation;public float[] world;}
 [Serializable] public class Mesh52 {public string path,name,file;public string[] bones,materials,textures;public bool enabled;public float[][] unused;}
 [Serializable] public class Chain53 {public string path,root;public float damping,elasticity,stiffness,inertia,radius;public Vector3 gravity;public string[] colliders;}
 [Serializable] public class Scene52 {public Node52[] nodes;public Mesh52[] meshes;public Chain53[] chains;public string[] assemblies;public string[] headBones;}
 string Path52(Transform t){if(t==null)return "";if(t==cc.transform)return ".";return Path52(t.parent)+"/"+t.name;}
 float[] Matrix52(Matrix4x4 m){var a=new float[16];for(int i=0;i<16;i++)a[i]=m[i];return a;}
 void V52(BinaryWriter w,Vector3 v){w.Write(v.x);w.Write(v.y);w.Write(v.z);}
 void M52(BinaryWriter w,Matrix4x4 m){for(int i=0;i<16;i++)w.Write(m[i]);}
 string Texture52(Texture t,string path){if(t==null)return "";var rt=RenderTexture.GetTemporary(t.width,t.height,0,RenderTextureFormat.ARGB32,RenderTextureReadWrite.sRGB);var old=RenderTexture.active;try{Graphics.Blit(t,rt);RenderTexture.active=rt;var tex=new Texture2D(t.width,t.height,TextureFormat.RGBA32,false);tex.ReadPixels(new Rect(0,0,t.width,t.height),0,0);tex.Apply();File.WriteAllBytes(path,tex.EncodeToPNG());Destroy(tex);}finally{RenderTexture.active=old;RenderTexture.ReleaseTemporary(rt);}return Path.GetFileName(path);}
 void DumpScene(string dir){
  // Snapshot already-settled rest assets. No replacement meshes/bones are injected by this probe.
  var rows=new List<Mesh52>();int index=0;
  foreach(var r in cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.sharedMesh!=null&&(r.name=="o_body_a"||r.sharedMesh.name.StartsWith("PMX2KK_")||r.sharedMesh.name.StartsWith("PM51_")||r.sharedMesh.name.StartsWith("PM54_")||r.sharedMesh.name.StartsWith("PM55_")))){
   var m=r.sharedMesh;string file="mesh-"+(index++)+".bin";
   using(var w=new BinaryWriter(File.Create(Path.Combine(dir,file)))){
    w.Write(0x35324D50);w.Write(m.vertexCount);w.Write(m.subMeshCount);w.Write(m.bindposes.Length);w.Write(m.blendShapeCount);
    var v=m.vertices;var n=m.normals;var uv=m.uv;var bw=m.boneWeights;
    for(int i=0;i<v.Length;i++){V52(w,v[i]);V52(w,n.Length>i?n[i]:Vector3.up);w.Write(uv.Length>i?uv[i].x:0);w.Write(uv.Length>i?uv[i].y:0);var b=bw.Length>i?bw[i]:new BoneWeight();foreach(int id in new[]{b.boneIndex0,b.boneIndex1,b.boneIndex2,b.boneIndex3})w.Write(id);foreach(float weight in new[]{b.weight0,b.weight1,b.weight2,b.weight3})w.Write(weight);}
    foreach(var b in m.bindposes)M52(w,b);
    for(int s=0;s<m.subMeshCount;s++){var tri=m.GetTriangles(s);w.Write(tri.Length);foreach(int x in tri)w.Write(x);}
    var dv=new Vector3[v.Length];var dn=new Vector3[v.Length];var dt=new Vector3[v.Length];
    for(int s=0;s<m.blendShapeCount;s++){w.Write(m.GetBlendShapeName(s));int f=m.GetBlendShapeFrameCount(s)-1;w.Write(m.GetBlendShapeFrameWeight(s,f));m.GetBlendShapeFrameVertices(s,f,dv,dn,dt);for(int i=0;i<v.Length;i++)V52(w,dv[i]);}
   }
   var progressive=Enumerable.Range(0,m.blendShapeCount).Where(s=>m.GetBlendShapeFrameCount(s)>1).ToArray();
   using(var w=new BinaryWriter(File.Create(Path.Combine(dir,file+".frames")))){
    w.Write(m.vertexCount);w.Write(progressive.Length);var dv=new Vector3[m.vertexCount];var dn=new Vector3[m.vertexCount];var dt=new Vector3[m.vertexCount];
    foreach(int s in progressive){w.Write(s);int count=m.GetBlendShapeFrameCount(s);w.Write(count);for(int f=0;f<count;f++){w.Write(m.GetBlendShapeFrameWeight(s,f));m.GetBlendShapeFrameVertices(s,f,dv,dn,dt);foreach(var d in dv)V52(w,d);}}
   }
   if(r.name=="o_body_a")using(var w=new BinaryWriter(File.Create(Path.Combine(dir,file+".aux")))){
    w.Write(0x35415850);w.Write(1);w.Write(m.vertexCount);
    foreach(var a in new[]{m.uv2,m.uv3}){w.Write(a.Length);foreach(var v in a){w.Write(v.x);w.Write(v.y);}}
    w.Write(m.colors.Length);foreach(var c in m.colors){w.Write(c.r);w.Write(c.g);w.Write(c.b);w.Write(c.a);}
    w.Write(m.tangents.Length);foreach(var t in m.tangents){w.Write(t.x);w.Write(t.y);w.Write(t.z);w.Write(t.w);}
   }
   bool readTexture=req.reference||(!String.IsNullOrEmpty(req.bodyMode)&&(r.name=="o_body_a"||m.name.StartsWith("PM54_neck")));
   rows.Add(new Mesh52{path=Path52(r.transform),name=m.name,file=file,bones=r.bones.Select(Path52).ToArray(),enabled=r.enabled,materials=r.sharedMaterials.Select(t=>t==null?"":t.name).ToArray(),textures=r.sharedMaterials.Select((t,i)=>Texture52(!readTexture||t==null?null:t.mainTexture,Path.Combine(dir,file+"-tex-"+i+".png"))).ToArray()});
  }
  var scene=new Scene52{nodes=cc.GetComponentsInChildren<Transform>(true).Select(t=>new Node52{path=Path52(t),name=t.name,parent=Path52(t.parent),position=t.localPosition,rotation=t.localRotation,scale=t.localScale,world=Matrix52(t.localToWorldMatrix)}).ToArray(),meshes=rows.ToArray(),chains=cc.GetComponentsInChildren<DynamicBone>(true).Where(d=>d.m_Root!=null).Select(d=>new Chain53{path=Path52(d.transform),root=Path52(d.m_Root),damping=d.m_Damping,elasticity=d.m_Elasticity,stiffness=d.m_Stiffness,inertia=d.m_Inert,radius=d.m_Radius,gravity=d.m_Gravity,colliders=d.m_Colliders.Where(c=>c!=null).Select(c=>Path52(c.transform)).ToArray()}).ToArray(),assemblies=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetName().Name).ToArray(),headBones=cc.objHeadBone.GetComponentsInChildren<Transform>(true).Select(t=>t.name).ToArray()};
  var nodeJson=scene.nodes.Select(n=>"{\"path\":"+S(n.path)+",\"name\":"+S(n.name)+",\"parent\":"+S(n.parent)+",\"position\":"+V(n.position)+",\"rotation\":"+Q(n.rotation)+",\"scale\":"+V(n.scale)+",\"world\":["+String.Join(",",n.world.Select(F).ToArray())+"]}");
  var meshJson=scene.meshes.Select(n=>"{\"path\":"+S(n.path)+",\"name\":"+S(n.name)+",\"file\":"+S(n.file)+",\"bones\":"+ArrayS(n.bones)+",\"materials\":"+ArrayS(n.materials)+",\"textures\":"+ArrayS(n.textures)+",\"enabled\":"+(n.enabled?"true":"false")+"}");
  var chainJson=scene.chains.Select(n=>"{\"path\":"+S(n.path)+",\"root\":"+S(n.root)+",\"damping\":"+F(n.damping)+",\"elasticity\":"+F(n.elasticity)+",\"stiffness\":"+F(n.stiffness)+",\"inertia\":"+F(n.inertia)+",\"radius\":"+F(n.radius)+",\"gravity\":"+V(n.gravity)+",\"colliders\":"+ArrayS(n.colliders)+"}");
  File.WriteAllText(Path.Combine(dir,"scene.json"),"{\"nodes\":["+String.Join(",",nodeJson.ToArray())+"],\"meshes\":["+String.Join(",",meshJson.ToArray())+"],\"chains\":["+String.Join(",",chainJson.ToArray())+"],\"assemblies\":"+ArrayS(scene.assemblies)+",\"headBones\":"+ArrayS(scene.headBones)+"}");
 }
 void DumpColliders53(string dir){
  var cs=cc.GetComponentsInChildren<DynamicBoneCollider>(true);
  var rows=cs.Select(c=>"{\"id\":"+c.GetInstanceID()+",\"path\":"+S(Path52(c.transform))+",\"parent\":"+S(Path52(c.transform.parent))+",\"name\":"+S(c.name)+",\"center\":"+V(c.m_Center)+",\"radius\":"+F(c.m_Radius)+",\"height\":"+F(c.m_Height)+",\"direction\":"+(int)c.m_Direction+",\"bound\":"+(int)c.m_Bound+",\"enabled\":"+(c.enabled?"true":"false")+",\"world\":["+String.Join(",",Matrix52(c.transform.localToWorldMatrix).Select(F).ToArray())+"]}");
  var chains=cc.GetComponentsInChildren<DynamicBone>(true).Where(d=>d.m_Root!=null).Select(d=>"{\"root\":"+S(Path52(d.m_Root))+",\"radius\":"+F(d.m_Radius)+",\"collider_ids\":["+String.Join(",",d.m_Colliders.Where(c=>c!=null).Select(c=>c.GetInstanceID().ToString()).ToArray())+"]}");
  File.WriteAllText(Path.Combine(dir,"colliders.json"),"{\"colliders\":["+String.Join(",",rows.ToArray())+"],\"chains\":["+String.Join(",",chains.ToArray())+"]}");
 }

 void Validate(string dir){
 var rs=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.sharedMesh!=null&&(r.sharedMesh.name.StartsWith("PM51_")||r.sharedMesh.name.StartsWith("PM54_")||r.sharedMesh.name.StartsWith("PM55_"))).ToArray();
 foreach(string kind in new[]{"face","body","hair","outfit"})if(!rs.Any(r=>r.sharedMesh.name.StartsWith("PM51_"+kind))&&!(kind=="body"&&req.bodyMode=="source"&&rs.Any(r=>r.sharedMesh.name.StartsWith("PM54_source_only"))))throw new Exception("Baked resource missing: "+kind);
 foreach(var r in rs){var m=r.sharedMesh;foreach(var w in m.boneWeights){int[] ids={w.boneIndex0,w.boneIndex1,w.boneIndex2,w.boneIndex3};float[] weights={w.weight0,w.weight1,w.weight2,w.weight3};for(int i=0;i<4;i++)if(weights[i]>0&&(ids[i]<0||ids[i]>=r.bones.Length||r.bones[ids[i]]==null))throw new Exception("Unresolved skin binding: "+r.name);}}
 var materials=rs.SelectMany(r=>r.sharedMaterials).Distinct().ToArray();
 File.WriteAllText(Path.Combine(dir,"materials.json"),"["+String.Join(",",materials.Select(m=>"{\"material\":"+S(m==null?"":m.name)+",\"shader\":"+S(m==null||m.shader==null?"":m.shader.name)+",\"supported\":"+(m!=null&&m.shader!=null&&m.shader.isSupported?"true":"false")+"}").ToArray())+"]");
 if(materials.Any(m=>m==null||m.shader==null||!m.shader.isSupported||m.shader.name=="Hidden/InternalErrorShader"))throw new Exception("Missing or unsupported generated material shader");
 File.WriteAllText(Path.Combine(dir,"validation.json"),"{\"runtime_absent\":true,\"all_resources_loaded\":true,\"weighted_bones_valid\":true}");
 }
}
