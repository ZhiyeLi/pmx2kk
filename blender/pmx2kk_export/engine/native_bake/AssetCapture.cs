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
 [Serializable] public class Request {public string card;public bool reference,verify;}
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
 if(req.verify)Validate(dir);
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
  foreach(var r in cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.sharedMesh!=null&&(r.name=="o_body_a"||r.sharedMesh.name.StartsWith("PMX2KK_")||r.sharedMesh.name.StartsWith("PM51_")))){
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
   rows.Add(new Mesh52{path=Path52(r.transform),name=m.name,file=file,bones=r.bones.Select(Path52).ToArray(),enabled=r.enabled,materials=r.sharedMaterials.Select(t=>t==null?"":t.name).ToArray(),textures=r.sharedMaterials.Select((t,i)=>Texture52(!req.reference||t==null?null:t.mainTexture,Path.Combine(dir,file+"-tex-"+i+".png"))).ToArray()});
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
 var rs=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.sharedMesh!=null&&r.sharedMesh.name.StartsWith("PM51_")).ToArray();
 foreach(string kind in new[]{"face","body","hair","outfit"})if(!rs.Any(r=>r.sharedMesh.name.StartsWith("PM51_"+kind)))throw new Exception("Baked resource missing: "+kind);
 foreach(var r in rs){var m=r.sharedMesh;foreach(var w in m.boneWeights){int[] ids={w.boneIndex0,w.boneIndex1,w.boneIndex2,w.boneIndex3};float[] weights={w.weight0,w.weight1,w.weight2,w.weight3};for(int i=0;i<4;i++)if(weights[i]>0&&(ids[i]<0||ids[i]>=r.bones.Length||r.bones[ids[i]]==null))throw new Exception("Unresolved skin binding: "+r.name);}}
 File.WriteAllText(Path.Combine(dir,"validation.json"),"{\"runtime_absent\":true,\"all_resources_loaded\":true,\"weighted_bones_valid\":true}");
 }
}
