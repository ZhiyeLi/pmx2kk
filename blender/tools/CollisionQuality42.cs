using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
public partial class RegressionProbe0310 {
 IEnumerator FastCollisionMotion42(string dir){
  var type=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("KKVMDPlayPlugin.VMDAnimationController")).FirstOrDefault(t=>t!=null);
  if(type==null)throw new Exception("Fast collision acceptance requires the isolated VMD test plugin");
  var vmd=type.GetMethod("Install",BF|System.Reflection.BindingFlags.Static).Invoke(null,new object[]{cc});
  type.GetMethod("LoadVMDAnimation",new[]{typeof(string)}).Invoke(vmd,new object[]{Path.Combine(Root,"work/collision042/arm-turn-fast.vmd")});
  yield return new WaitForSecondsRealtime(2);
  type.GetProperty("VMDAnimEnabled").SetValue(vmd,true,null);type.GetProperty("Loop").SetValue(vmd,true,null);type.GetMethod("Play").Invoke(vmd,null);
  try{for(int f=0;f<120;f++){yield return new WaitForEndOfFrame();if(f%10==0){CollisionStats42(dir,20,f);CollisionQuality42(dir,"fast-"+f);}}}
  finally{type.GetMethod("Stop").Invoke(vmd,null);type.GetProperty("VMDAnimEnabled").SetValue(vmd,false,null);}
 }
 void CollisionContracts42(string dir){
  var type=Bridge().GetType().Assembly.GetType("PMX2KK.CollisionShape42");if(type==null)return;
  var go=new GameObject("Owned capsule contract fixture");var collider=go.AddComponent<DynamicBoneCollider>();var random=new System.Random(42012);float maximum=0;int tested=0,missed=0;
  Func<float> sample=()=>((float)random.NextDouble()*2-1);
  try{
   for(int test=0;test<240;test++){
    go.transform.position=new Vector3(sample(),sample(),sample());go.transform.rotation=Quaternion.Euler(sample()*180,sample()*180,sample()*180);go.transform.localScale=new Vector3(sample()*2,sample()*2,sample()*2);
    collider.m_Center=new Vector3(sample(),sample(),sample())*.1f;collider.m_Radius=.03f+(float)random.NextDouble()*.3f;collider.m_Height=test%4==0?0:.1f+(float)random.NextDouble();collider.m_Direction=(DynamicBoneCollider.Direction)(test%3);collider.m_Bound=(DynamicBoneCollider.Bound)(test%2);
    var snapshot=Activator.CreateInstance(type);type.GetMethod("Read").Invoke(snapshot,new object[]{collider});
    for(int point=0;point<20;point++){
     var p=go.transform.position+new Vector3(sample(),sample(),sample())*.7f;float radius=(float)random.NextDouble()*.08f;var expected=p;collider.Collide(ref expected,radius);object[] args={p,radius};type.GetMethod("Project").Invoke(snapshot,args);float error=Vector3.Distance(expected,(Vector3)args[0]);maximum=Mathf.Max(maximum,error);tested++;
     bool intersects=(bool)type.GetMethod("Intersects").Invoke(snapshot,new object[]{p-Vector3.one*radius,p+Vector3.one*radius});if(Vector3.Distance(p,expected)>1e-6f&&!intersects)missed++;
    }
   }
   File.WriteAllText(Path.Combine(dir,"capsule-contract.json"),"{\"samples\":"+tested+",\"maximum_error\":"+F(maximum)+",\"broadphase_misses\":"+missed+"}");if(maximum>5e-6f||missed>0)throw new Exception("KK capsule snapshot differs from native collider");
  }finally{Destroy(go);}
 }
 void CollisionStats42(string dir,int step,int frame){
  var rows=new List<string>();foreach(var db in cc.GetComponentsInChildren<DynamicBone>(true)){
   var data=db.GetComponent("PhysicsRadii35");if(data==null||data.GetType().GetField("CandidateCount")==null)continue;
   rows.Add("{\"chain\":"+S(db.name)+",\"particles\":"+((Array)Field(data,"Particles")).Length+","+String.Join(",",new[]{"TotalColliderCount","CandidateCount","PairTests","Contacts","Iterations","Reselections","ResidualPenetration","ResidualLength"}.Select(n=>S(n)+":"+Convert.ToSingle(Field(data,n)).ToString("R",System.Globalization.CultureInfo.InvariantCulture)).ToArray())+"}");
  }File.AppendAllText(Path.Combine(dir,"collision-stats.jsonl"),"{\"step\":"+step+",\"frame\":"+frame+",\"chains\":["+String.Join(",",rows.ToArray())+"]}\n");
 }
 Vector3[] SkinPoints44(object skin,Dictionary<SkinnedMeshRenderer,Vector3[]> cache){var r=(SkinnedMeshRenderer)Field(skin,"renderer");Vector3[] p;if(!cache.TryGetValue(r,out p)){p=WorldVertices(r);cache[r]=p;}var field=skin.GetType().GetField("sourceIndices",BF);if(field==null)return p;return ((int[])field.GetValue(skin)).Select(i=>p[i]).ToArray();}
 void CollisionQuality42(string dir,string label){
  var cloth=Field(Bridge(),"cloth");if(cloth==null)return;
  var bones=((IEnumerable)Field(cloth,"bones")).Cast<object>().ToArray();var transforms=bones.Select(b=>(Transform)Field(b,"t")).ToArray();var positions=transforms.Select(t=>t.localPosition).ToArray();var rotations=transforms.Select(t=>t.localRotation).ToArray();var scales=transforms.Select(t=>t.localScale).ToArray();bool intrinsic=bones.Length>0&&bones[0].GetType().GetField("source",BF)!=null;
  var skins=((IEnumerable)Field(cloth,"skins")).Cast<object>().Where(s=>{var r=(SkinnedMeshRenderer)Field(s,"renderer");return r!=null&&r.enabled&&r.gameObject.activeInHierarchy;}).ToArray();
  var rest=new List<Vector3[]>();
  try{for(int i=0;i<bones.Length;i++){transforms[i].localPosition=(Vector3)Field(bones[i],"rest");transforms[i].localRotation=(Quaternion)Field(bones[i],"rotation");if(intrinsic)transforms[i].localScale=(Vector3)Field(bones[i],"scale");}var cache=new Dictionary<SkinnedMeshRenderer,Vector3[]>();foreach(var s in skins)rest.Add(SkinPoints44(s,cache));}
  finally{for(int i=0;i<bones.Length;i++){transforms[i].localPosition=positions[i];transforms[i].localRotation=rotations[i];transforms[i].localScale=scales[i];}}
  var currentCache=new Dictionary<SkinnedMeshRenderer,Vector3[]>();
  int edges=0,invalid=0;float excess=0,maximum=1;for(int s=0;s<skins.Length;s++){
   var current=SkinPoints44(skins[s],currentCache);var pairs=(int[])Field(skins[s],"edges");for(int i=0;i<pairs.Length;i+=2){float length=Vector3.Distance(rest[s][pairs[i]],rest[s][pairs[i+1]]),actual=Vector3.Distance(current[pairs[i]],current[pairs[i+1]]),limit=Mathf.Max(length*(intrinsic?1.2f:1.75f),length+.0005f)*1.0011f;
    edges++;maximum=Mathf.Max(maximum,actual/Mathf.Max(length,.0005f));excess=Mathf.Max(excess,actual-limit);if(actual>limit+2e-6f)invalid++;
   }
  }
  var contacts=new List<string>();int misses=0;float residual=0;
  foreach(var db in cc.GetComponentsInChildren<DynamicBone>(true)){
   var data=db.GetComponent("PhysicsRadii35");if(data==null)continue;var allField=data.GetType().GetField("AllColliders",BF);var all=allField==null?db.m_Colliders:(List<DynamicBoneCollider>)allField.GetValue(data);var particles=((IEnumerable)Field(data,"Particles")).Cast<object>().ToArray();
   float depth=0;for(int i=1;i<particles.Length;i++){
    var particleBones=(Transform[])Field(data,"Bones");var p=particleBones[i]==null?(Vector3)Field(particles[i],"m_Position"):particleBones[i].position;float radius=(float)Field(particles[i],"m_Radius")*Mathf.Abs(db.transform.lossyScale.x);
    foreach(var c in all)if(c!=null&&c.enabled&&c.gameObject.activeInHierarchy){var q=p;c.Collide(ref q,radius);float value=Vector3.Distance(p,q);depth=Mathf.Max(depth,value);if(value>.0001f&&!db.m_Colliders.Contains(c))misses++;}
   }residual=Mathf.Max(residual,depth);contacts.Add("{\"name\":"+S(db.name)+",\"remaining\":"+F(depth)+"}");
  }
  File.WriteAllText(Path.Combine(dir,label+"-independent-quality.json"),"{\"edges\":"+edges+",\"violations\":"+invalid+",\"maximum_excess\":"+F(excess)+",\"maximum_ratio\":"+F(maximum)+",\"noncandidate_contacts\":"+misses+",\"maximum_remaining_contact\":"+F(residual)+",\"chains\":["+String.Join(",",contacts.ToArray())+"]}");
  if(invalid>0)throw new Exception("Full mesh verification failed: "+invalid+" edges");
 }
}
