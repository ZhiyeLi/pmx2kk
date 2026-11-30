using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
public partial class RegressionProbe0310 {
 static readonly Dictionary<Transform,Vector3> referenceBase=new Dictionary<Transform,Vector3>();static float referencePulse,referenceAmplitude;
 static readonly Dictionary<DynamicBone_Ver02,string> nativeTargets=new Dictionary<DynamicBone_Ver02,string>();
 public static void BeforeNativeSolveTest(DynamicBone_Ver02 __instance){if(self==null||self.cc==null||__instance.GetComponentInParent<ChaControl>()!=self.cc)return;nativeTargets[__instance]="["+String.Join(",",((IEnumerable)Field(__instance,"Particles")).Cast<DynamicBone_Ver02.Particle>().Where(p=>p.Transform!=null).Select(p=>"{\"bone\":"+S(p.Transform.name)+",\"position\":"+V(p.Transform.localPosition)+",\"refPosition\":"+V(p.refTrans.localPosition)+",\"local\":"+V(p.LocalPosition)+"}").ToArray())+"]";}
 public static void BeforeNativeRestTest(DynamicBone_Ver02 __instance){if(self==null||self.cc==null||__instance.GetComponentInParent<ChaControl>()!=self.cc)return;foreach(var p in referenceBase)if(p.Key!=null)p.Key.localPosition=p.Value+new Vector3(referenceAmplitude*.6f,referenceAmplitude*.3f,referenceAmplitude)*referencePulse;}
 void ContactAudit(string dir){
  var body=(SkinnedMeshRenderer)Field(Bridge(),"Body");var surface=WorldVertices(body);var rows=new List<string>();foreach(var h in cc.objHitBody.GetComponentsInChildren<SkinnedMeshRenderer>(true)){var v=WorldVertices(h);var distances=new List<float>();for(int i=0;i<v.Length;i+=3){float best=Single.MaxValue;foreach(var p in surface)best=Mathf.Min(best,(p-v[i]).sqrMagnitude);distances.Add(Mathf.Sqrt(best));}distances.Sort();rows.Add("{\"name\":"+S(h.name)+",\"median\":"+F(distances[distances.Count/2])+",\"p95\":"+F(distances[(int)(distances.Count*.95f)])+"}");}File.WriteAllText(Path.Combine(dir,"contact-surface.json"),"["+String.Join(",",rows.ToArray())+"]");
 }
 void StressDump(string dir,string label){
  var bridge=Bridge();File.WriteAllText(Path.Combine(dir,label+"-bridge.json"),JsonUtility.ToJson(bridge));
  var motion=Field(bridge,"nativeMotion");var refs=(IDictionary)Field(motion,"referenceRest");File.WriteAllLines(Path.Combine(dir,label+"-reference-rest.txt"),refs.Keys.Cast<Transform>().Select(t=>t.name+" "+t.GetInstanceID()).ToArray());
  File.WriteAllText(Path.Combine(dir,label+"-particles.json"),"["+String.Join(",",cc.GetComponentsInChildren<DynamicBone_Ver02>(true).Select(d=>"{\"name\":"+S(d.Comment)+",\"particles\":["+String.Join(",",((IEnumerable)Field(d,"Particles")).Cast<DynamicBone_Ver02.Particle>().Select(p=>"{\"bone\":"+S(p.Transform==null?"":p.Transform.name)+",\"ref\":"+S(p.refTrans==null?"":p.refTrans.name)+",\"id\":"+(p.refTrans==null?0:p.refTrans.GetInstanceID())+",\"local\":"+V(p.LocalPosition)+"}").ToArray())+"]}").ToArray())+"]");
  File.WriteAllText(Path.Combine(dir,"runtime.json"),LitJson.JsonMapper.ToJson(Field(bridge,"Config")));
  var rows=cc.GetComponentsInChildren<Transform>(true).Select(t=>"{\"name\":"+S(t.name)+",\"id\":"+t.GetInstanceID()+",\"parent\":"+(t.parent==null?0:t.parent.GetInstanceID())+",\"position\":"+V(t.position)+",\"local\":"+V(t.localPosition)+",\"scale\":"+V(t.localScale)+",\"rotation\":["+F(t.localRotation.x)+","+F(t.localRotation.y)+","+F(t.localRotation.z)+","+F(t.localRotation.w)+"]}");
  File.WriteAllText(Path.Combine(dir,label+"-transforms.json"),"["+String.Join(",",rows.ToArray())+"]");
  var cols=cc.GetComponentsInChildren<Collider>(true).Select(c=>"{\"name\":"+S(c.name)+",\"type\":"+S(c.GetType().Name)+",\"enabled\":"+(c.enabled?"true":"false")+",\"center\":"+V(c.bounds.center)+",\"size\":"+V(c.bounds.size)+",\"mesh\":"+S(c is MeshCollider&&((MeshCollider)c).sharedMesh!=null?((MeshCollider)c).sharedMesh.name:"")+"}");
  File.WriteAllText(Path.Combine(dir,label+"-colliders.json"),"["+String.Join(",",cols.ToArray())+"]");
  File.WriteAllText(Path.Combine(dir,label+"-components.txt"),String.Join("\n",cc.GetComponentsInChildren<Component>(true).Where(c=>c!=null&&(c.GetType().Name.Contains("Hit")||c.GetType().Name.Contains("Bust"))).Select(c=>c.name+" "+c.GetType().FullName+" "+JsonUtility.ToJson(c)).ToArray()));
  foreach(var db in cc.GetComponentsInChildren<DynamicBone_Ver02>(true))File.WriteAllText(Path.Combine(dir,label+"-native-"+db.GetInstanceID()+".json"),JsonUtility.ToJson(db));
  File.WriteAllLines(Path.Combine(dir,label+"-source-states.txt"),cc.GetComponentsInChildren<DynamicBone>(true).Where(d=>d.name.StartsWith("PMX2KK")).Select(d=>d.name+" enabled="+d.enabled+" active="+d.gameObject.activeInHierarchy+" weight="+d.GetWeight()+" data="+JsonUtility.ToJson(d.GetComponent("PhysicsRadii35"))).ToArray());
  File.WriteAllText(Path.Combine(dir,label+"-dynamic-colliders.json"),"["+String.Join(",",UnityEngine.Resources.FindObjectsOfTypeAll<DynamicBoneCollider>().Where(c=>c.gameObject.scene.IsValid()).Select(c=>"{\"name\":"+S(c.name)+",\"parent\":"+S(c.transform.parent==null?"":c.transform.parent.name)+",\"position\":"+V(c.transform.position)+",\"scale\":"+V(c.transform.lossyScale)+",\"center\":"+V(c.m_Center)+",\"radius\":"+F(c.m_Radius)+",\"height\":"+F(c.m_Height)+"}").ToArray())+"]");
 }
 class StressSkin {public SkinnedMeshRenderer renderer;public int[] edges;public float[] lengths;public Vector3[] previous;}
 void StressEdges(string dir,string label,StressSkin skin,Vector3[] p){
  var r=skin.renderer;var rows=Enumerable.Range(0,skin.lengths.Length).Select(i=>new{index=i,ratio=Vector3.Distance(p[skin.edges[i*2]],p[skin.edges[i*2+1]])/skin.lengths[i]}).OrderByDescending(v=>v.ratio).Take(30).Select(v=>{int a=skin.edges[v.index*2],b=skin.edges[v.index*2+1];return "{\"a\":"+a+",\"b\":"+b+",\"ratio\":"+F(v.ratio)+",\"length\":"+F(skin.lengths[v.index])+",\"pa\":"+V(p[a])+",\"pb\":"+V(p[b])+",\"wa\":"+S(WeightRow(r,a))+",\"wb\":"+S(WeightRow(r,b))+"}";});
  File.WriteAllText(Path.Combine(dir,label+"-edges-"+r.sharedMesh.name.Split(' ')[0]+".json"),"["+String.Join(",",rows.ToArray())+"]");
 }
 IEnumerator StressAudit(string dir){
  CollisionContracts42(dir);
  if(owned!=null)owned.LoadAnime(0,0,0,0);for(int f=0;f<90;f++)yield return null;
  if(dir.Contains("no-secondary"))foreach(var d in cc.GetComponentsInChildren<DynamicBone>(true).Where(d=>d.name.StartsWith("PMX2KK"))){d.enabled=false;typeof(DynamicBone).GetMethod("InitTransforms",BF).Invoke(d,null);}
  yield return new WaitForEndOfFrame();StressDump(dir,"rest");CaptureView(dir,"rest-front",0,0,false);CaptureView(dir,"rest-side",90,0,false);
  cc.LoadHitObject();for(int f=0;f<3;f++)yield return null;StressDump(dir,"hit");ContactAudit(dir);
  var skins=new List<StressSkin>();foreach(var r in cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.enabled&&r.sharedMesh!=null&&r.sharedMesh.name.StartsWith("PMX2KK_"))){var p=WorldVertices(r);var tri=r.sharedMesh.triangles;var edges=new List<int>();var len=new List<float>();for(int i=0;i<tri.Length;i+=3)for(int j=0;j<3;j++){int a=tri[i+j],b=tri[i+(j+1)%3];float l=Vector3.Distance(p[a],p[b]);if(l<.0005f)continue;edges.Add(a);edges.Add(b);len.Add(l);}skins.Add(new StressSkin{renderer=r,edges=edges.ToArray(),lengths=len.ToArray(),previous=p});}
  int[][] poses={new[]{0,0,1},new[]{0,8,0},new[]{0,4,14},new[]{0,7,15},new[]{0,3,0},new[]{0,0,0}};
  for(int step=0;step<(owned==null?0:12);step++){
   int[] q=poses[step%poses.Length];if(Singleton<Studio.Info>.Instance.dicAnimeLoadInfo[q[0]][q[1]][q[2]] is Studio.Info.HAnimeLoadInfo)throw new Exception("Only ordinary poses");owned.LoadAnime(q[0],q[1],q[2],0);
   for(int f=0;f<50;f++){
    yield return new WaitForEndOfFrame();
    if(f==0||f==1||f==5||f==20||f==49){CollisionStats42(dir,step,f);if(step<3&&f==49)CollisionQuality42(dir,"step-"+step);var rows=new List<string>();foreach(var s in skins){var p=WorldVertices(s.renderer);var ratios=new float[s.lengths.Length];float speed=0;for(int i=0;i<p.Length;i++)speed=Mathf.Max(speed,Vector3.Distance(p[i],s.previous[i]));for(int i=0;i<ratios.Length;i++)ratios[i]=Vector3.Distance(p[s.edges[i*2]],p[s.edges[i*2+1]])/s.lengths[i];if(step<3&&(f==5||f==49))StressEdges(dir,"step-"+step+"-"+f,s,p);Array.Sort(ratios);rows.Add("{\"name\":"+S(s.renderer.sharedMesh.name)+",\"p99\":"+F(ratios[(int)(ratios.Length*.99f)])+",\"maximum\":"+F(ratios.Last())+",\"jump\":"+F(speed)+"}");s.previous=p;}File.AppendAllText(Path.Combine(dir,"stress.jsonl"),"{\"sourceBlend\":"+F((float)Field(Bridge(),"SourcePhysicsBlend"))+",\"strain\":"+F((float)Field(Bridge(),"SourcePhysicsMaximumStrain"))+",\"dt\":"+F(Time.unscaledDeltaTime)+",\"step\":"+step+",\"frame\":"+f+",\"meshes\":["+String.Join(",",rows.ToArray())+"]}\n");}
    if((step<6&&f==5)||(step==5&&f==49)){CaptureView(dir,"snap-"+step+"-"+f,35,0,false);CaptureView(dir,"snap-"+step+"-"+f+"-back",145,0,false);}
   }
  }
  if(owned!=null)owned.LoadAnime(0,0,0,0);for(int f=0;f<120;f++)yield return null;
  StressDump(dir,"after");
  if(dir.Contains("collision042")){var fast=FastCollisionMotion42(dir);while(fast.MoveNext())yield return fast.Current;yield break;}
  var dbs=cc.GetComponentsInChildren<DynamicBone_Ver02>(true);var forces=dbs.Select(d=>d.Force).ToArray();
  for(int f=0;f<240;f++){for(int i=0;i<dbs.Length;i++)dbs[i].Force=forces[i]+(f<12?new Vector3(.0005f,0,.0002f):Vector3.zero);yield return new WaitForEndOfFrame();var rows=dbs.Select(d=>"{\"name\":"+S(d.name)+",\"positions\":["+String.Join(",",d.Bones.Select(t=>V(t.localPosition)).ToArray())+"]}");File.AppendAllText(Path.Combine(dir,"settle.jsonl"),"{\"frame\":"+f+",\"bodies\":["+String.Join(",",rows.ToArray())+"]}\n");}
  for(int i=0;i<dbs.Length;i++)dbs[i].Force=forces[i];
  referenceBase.Clear();foreach(var d in dbs)foreach(var p in ((IEnumerable)Field(d,"Particles")).Cast<DynamicBone_Ver02.Particle>())if(p.refTrans!=null&&p.refTrans!=p.Transform&&!referenceBase.ContainsKey(p.refTrans))referenceBase[p.refTrans]=p.refTrans.localPosition;
  File.WriteAllLines(Path.Combine(dir,"interaction-references.txt"),referenceBase.Keys.Select(t=>t.name+" "+t.GetInstanceID()).ToArray());StressDump(dir,"pre-interaction");
  referenceAmplitude=ViewBounds(false).size.y*.004f;
  for(int f=0;f<300;f++){
   int phase=f%100;referencePulse=phase<25?Mathf.Sin(phase/25f*Mathf.PI):0;yield return new WaitForEndOfFrame();var rows=dbs.Select(d=>"{\"name\":"+S(d.Comment)+",\"enabled\":"+(d.enabled?"true":"false")+",\"weight\":"+F(d.GetWeight())+",\"target\":"+nativeTargets[d]+",\"positions\":["+String.Join(",",d.Bones.Select(t=>V(t.localPosition)).ToArray())+"]}");File.AppendAllText(Path.Combine(dir,"interaction.jsonl"),"{\"frame\":"+f+",\"pulse\":"+F(referencePulse)+",\"amplitude\":"+F(referenceAmplitude)+",\"bodies\":["+String.Join(",",rows.ToArray())+"]}\n");
  }
  foreach(var p in referenceBase)if(p.Key!=null)p.Key.localPosition=p.Value;referenceBase.Clear();referencePulse=0;
  var sources=cc.GetComponentsInChildren<DynamicBone>(true).Where(d=>d.name.StartsWith("PMX2KK")).ToArray();var sourceForces=sources.Select(d=>d.m_Force).ToArray();var sourceBones=cc.GetComponentsInChildren<Transform>(true).Where(t=>t.name.StartsWith("PMX2KK dynamic ")).ToArray();var initial=sourceBones.Select(t=>t.localPosition).ToArray();var rotations=sourceBones.Select(t=>t.localRotation).ToArray();
  for(int f=0;f<180;f++){for(int i=0;i<sources.Length;i++)sources[i].m_Force=sourceForces[i]+(f<20?new Vector3(.0003f,.0001f,0):Vector3.zero);yield return new WaitForEndOfFrame();File.AppendAllText(Path.Combine(dir,"source-motion.jsonl"),"{\"frame\":"+f+",\"blend\":"+F((float)Field(Bridge(),"SourcePhysicsBlend"))+",\"strain\":"+F((float)Field(Bridge(),"SourcePhysicsMaximumStrain"))+",\"move\":"+F(sourceBones.Select((t,i)=>Vector3.Distance(t.localPosition,initial[i])).DefaultIfEmpty().Max())+",\"angle\":"+F(sourceBones.Select((t,i)=>Quaternion.Angle(t.localRotation,rotations[i])).DefaultIfEmpty().Max())+"}\n");}for(int i=0;i<sources.Length;i++)sources[i].m_Force=sourceForces[i];StressDump(dir,"final");
 }
}

