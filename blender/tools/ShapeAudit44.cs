using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
public partial class RegressionProbe0310 {
 [Serializable] class Mesh44 {public string name;public string[] bones,materials;public float[] vertices,weights;public int[] indices;public int[] triangles;public int[][] submeshes;}
 List<StressSkin> Reference44(){
  var result=new List<StressSkin>();
  foreach(var r in cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.enabled&&r.sharedMesh!=null&&(r.sharedMesh.name.StartsWith("PMX2KK_outfit")||r.sharedMesh.name.StartsWith("PMX2KK_hair")))){
   var p=WorldVertices(r);var pairs=new HashSet<long>();var tri=r.sharedMesh.triangles;
   for(int i=0;i<tri.Length;i+=3)for(int j=0;j<3;j++){int a=tri[i+j],b=tri[i+(j+1)%3];if(Vector3.Distance(p[a],p[b])>.0005f)pairs.Add(((long)Math.Min(a,b)<<32)|(uint)Math.Max(a,b));}
   var edges=pairs.SelectMany(e=>new[]{(int)(e>>32),(int)e}).ToArray();result.Add(new StressSkin{renderer=r,edges=edges,lengths=Enumerable.Range(0,edges.Length/2).Select(i=>Vector3.Distance(p[edges[i*2]],p[edges[i*2+1]])).ToArray()});
  }return result;
 }
 void Surface44(string dir,string label,List<StressSkin> skins){
  var rows=new List<string>();int id=0;foreach(var s in skins){var p=WorldVertices(s.renderer);using(var writer=new BinaryWriter(File.Open(Path.Combine(dir,label+"-mesh-"+(id++)+".bin"),FileMode.Create)))foreach(var v in p){writer.Write(v.x);writer.Write(v.y);writer.Write(v.z);}var ratios=Enumerable.Range(0,s.lengths.Length).Select(i=>Vector3.Distance(p[s.edges[i*2]],p[s.edges[i*2+1]])/s.lengths[i]).OrderBy(x=>x).ToArray();StressEdges(dir,label,s,p);rows.Add("{\"mesh\":"+S(s.renderer.sharedMesh.name)+",\"edges\":"+ratios.Length+",\"p99\":"+F(ratios[(int)(ratios.Length*.99f)])+",\"max\":"+F(ratios.Last())+",\"above175\":"+ratios.Count(x=>x>1.75f)+"}");}
  File.WriteAllText(Path.Combine(dir,label+"-surface.json"),"["+String.Join(",",rows.ToArray())+"]");
 }
 void Rest44(Action action){
  var cloth=Field(Bridge(),"cloth");var bones=((IEnumerable)Field(cloth,"bones")).Cast<object>().ToArray();var ts=bones.Select(b=>(Transform)Field(b,"t")).ToArray();var ps=ts.Select(t=>t.localPosition).ToArray();var qs=ts.Select(t=>t.localRotation).ToArray();
  try{for(int i=0;i<ts.Length;i++){ts[i].localPosition=(Vector3)Field(bones[i],"rest");ts[i].localRotation=(Quaternion)Field(bones[i],"rotation");}action();}finally{for(int i=0;i<ts.Length;i++){ts[i].localPosition=ps[i];ts[i].localRotation=qs[i];}}
 }
 void Bones44(string dir,string label){
  File.WriteAllText(Path.Combine(dir,label+"-bones.json"),"["+String.Join(",",cc.GetComponentsInChildren<Transform>(true).Where(t=>(t.name.StartsWith("PMX2KK surface ") && !t.name.StartsWith("PMX2KK surface guard "))).Select(t=>"{\"name\":"+S(t.name)+",\"position\":"+V(t.position)+",\"local\":"+V(t.localPosition)+",\"rotation\":["+F(t.rotation.x)+","+F(t.rotation.y)+","+F(t.rotation.z)+","+F(t.rotation.w)+"]}").ToArray())+"]");
 }
 IEnumerator ShapeAudit44(string dir,Request req){shapeViews=true;
  if(owned!=null){
   var info=Singleton<Studio.Info>.Instance;var rows=new List<string>();foreach(var g in info.dicAnimeLoadInfo)foreach(var c in g.Value)foreach(var a in c.Value){var group=info.dicAGroupCategory[g.Key];rows.Add(g.Key+","+c.Key+","+a.Key+"\t"+group.name+"\t"+(group.dicCategory.ContainsKey(c.Key)?group.dicCategory[c.Key]:c.Key.ToString())+"\t"+a.Value.name+"\t"+a.Value.clip);}
   File.WriteAllLines(Path.Combine(dir,"animations.tsv"),rows.ToArray());if(String.IsNullOrEmpty(req.pose44))yield break;
   owned.LoadAnime(0,0,0,0);
  }
  for(int f=0;f<90;f++)yield return null;
  List<StressSkin> skins=null;Rest44(()=>{skins=Reference44();int id=0;foreach(var s in skins){var r=s.renderer;File.WriteAllText(Path.Combine(dir,"mesh-"+(id++)+".json"),LitJson.JsonMapper.ToJson(new Mesh44{name=r.sharedMesh.name,bones=r.bones.Select(t=>t.name).ToArray(),materials=r.sharedMaterials.Select(m=>m.name).ToArray(),vertices=WorldVertices(r).SelectMany(v=>new[]{v.x,v.y,v.z}).ToArray(),weights=r.sharedMesh.boneWeights.SelectMany(w=>new[]{w.weight0,w.weight1,w.weight2,w.weight3}).ToArray(),indices=r.sharedMesh.boneWeights.SelectMany(w=>new[]{w.boneIndex0,w.boneIndex1,w.boneIndex2,w.boneIndex3}).ToArray(),triangles=r.sharedMesh.triangles,submeshes=Enumerable.Range(0,r.sharedMesh.subMeshCount).Select(i=>r.sharedMesh.GetTriangles(i)).ToArray()}));}});StressDump(dir,"reference");CaptureView(dir,"reference-front",180,0,false);
  if(owned!=null){
   var pose=req.pose44.Split(',').Select(Int32.Parse).ToArray();if(pose.Length!=3)throw new Exception("Three animation IDs required");
   var selected=Singleton<Studio.Info>.Instance.dicAnimeLoadInfo[pose[0]][pose[1]][pose[2]];File.WriteAllText(Path.Combine(dir,"selected-motion.txt"),req.pose44+" "+selected.name+" "+selected.clip+"; single fully clothed character; no partner");
   owned.LoadAnime(pose[0],pose[1],pose[2],0);cc.animBody.speed=1;
  }
  var root=cc.transform;var oldP=root.localPosition;var oldQ=root.localRotation;float start=Time.unscaledTime;var track=new List<string>{"frame,dt,max_angle,max_distance,blend,resets"};
  var bones=cc.GetComponentsInChildren<Transform>(true).Where(t=>(t.name.StartsWith("PMX2KK surface ") && !t.name.StartsWith("PMX2KK surface guard "))).ToArray();if(bones.Length==0)bones=cc.GetComponentsInChildren<Transform>(true).Where(t=>t.name.StartsWith("PMX2KK dynamic ")).ToArray();File.WriteAllLines(Path.Combine(dir,"tracked-bones.txt"),bones.Select(t=>t.name).ToArray());var previous=bones.Select(t=>t.localRotation).ToArray();var positions=bones.Select(t=>t.localPosition).ToArray();
  for(int f=0;f<req.frames;f++){
   if(owned==null){float phase=(Time.unscaledTime-start)*Mathf.PI*1.3f;root.localPosition=oldP+new Vector3(0,0,.05f*Mathf.Sin(phase));root.localRotation=oldQ*Quaternion.Euler(18*Mathf.Sin(phase),0,0);}
   yield return new WaitForEndOfFrame();float angle=0,distance=0;for(int i=0;i<bones.Length;i++){angle=Mathf.Max(angle,Quaternion.Angle(previous[i],bones[i].localRotation));distance=Mathf.Max(distance,Vector3.Distance(positions[i],bones[i].localPosition));previous[i]=bones[i].localRotation;positions[i]=bones[i].localPosition;}
   track.Add(f+","+F(Time.unscaledDeltaTime)+","+F(angle)+","+F(distance)+","+F((float)Field(Bridge(),"SourcePhysicsBlend"))+","+cc.GetComponentsInChildren<DynamicBone>(true).Where(d=>d.GetComponent("PhysicsRadii35")!=null).Sum(d=>(int)Field(d.GetComponent("PhysicsRadii35"),"Resets")));
   if(f==120||f==240||f==360){string label="pose-"+f;StressDump(dir,label);CollisionQuality42(dir,label);Surface44(dir,label,skins);Bones44(dir,label);CaptureView(dir,label+"-front",35,-65,false);CaptureView(dir,label+"-side",90,-55,false);CaptureView(dir,label+"-face",25,0,true);Rest44(()=>{Surface44(dir,label+"-rest",skins);CaptureView(dir,label+"-rest",35,-65,false);});}
  }
  File.WriteAllLines(Path.Combine(dir,"motion.csv"),track.ToArray());root.localPosition=oldP;root.localRotation=oldQ;shapeViews=false;
 }
}
