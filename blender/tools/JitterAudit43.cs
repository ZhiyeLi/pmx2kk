using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
public partial class RegressionProbe0310 {
 void VelocityContract43(string dir){
  var type=Bridge().GetType().Assembly.GetType("PMX2KK.PhysicsContact35");var method=type.GetMethod("ConstrainedVelocity");if(method==null)return;
  var random=new System.Random(43013);int count=0;float excess=0;Func<float> value=()=>((float)random.NextDouble()*2-1);
  for(int i=0;i<1000;i++){var velocity=new Vector3(value(),value(),value());var correction=i%5==0?Vector3.zero:new Vector3(value(),value(),value());var result=(Vector3)method.Invoke(null,new object[]{velocity,correction});excess=Mathf.Max(excess,result.sqrMagnitude-velocity.sqrMagnitude);if(result.sqrMagnitude>velocity.sqrMagnitude+1e-5f||Vector3.Dot(result,correction)<-1e-5f)throw new Exception("Constraint correction injected velocity");count++;}
  File.WriteAllText(Path.Combine(dir,"velocity-contract.json"),"{\"samples\":"+count+",\"maximum_energy_increase\":"+F(excess)+"}");
 }
 IEnumerator JitterAudit43(string dir){
  VelocityContract43(dir);
  var bones=cc.GetComponentsInChildren<Transform>(true).Where(t=>t.name.StartsWith("PMX2KK dynamic ")).ToArray();
  File.WriteAllLines(Path.Combine(dir,"bones.txt"),bones.Select(t=>t.name).ToArray());
  var previous=bones.Select(t=>t.localRotation).ToArray();var delta=bones.Select(t=>Quaternion.identity).ToArray();var positions=bones.Select(t=>t.localPosition).ToArray();
  int[][] poses={new[]{0,0,1},new[]{0,3,0},new[]{0,8,0},new[]{0,8,0},new[]{0,4,14},new[]{0,8,0},new[]{0,8,0}};
  string[] names={"stand-held","walk","crouch-held","crouch-motion","stretch-held","tilted-held","tilted-motion"};
  for(int phase=0;phase<poses.Length;phase++){
   int[] q=poses[phase];if(Singleton<Studio.Info>.Instance.dicAnimeLoadInfo[q[0]][q[1]][q[2]] is Studio.Info.HAnimeLoadInfo)throw new Exception("Only ordinary motions");
   owned.objectInfo.changeAmount.rot=new Vector3(phase>=5?70:0,0,0);owned.LoadAnime(q[0],q[1],q[2],0);cc.animBody.speed=1;for(int f=0;f<60;f++)yield return null;
   bool held=names[phase].EndsWith("held");if(held)cc.animBody.speed=0;
   var rows=new List<string>{"frame,time,dt,blend,max_angle,max_acceleration,max_distance,bone,strain,animation_time,animation_speed"};
   using(var stream=new MemoryStream())using(var writer=new BinaryWriter(stream)){
    writer.Write(bones.Length);writer.Write(360);
    for(int f=0;f<360;f++){
     yield return new WaitForEndOfFrame();float angle=0,acceleration=0,distance=0;int worst=0;
     writer.Write(Time.unscaledDeltaTime);writer.Write((float)Field(Bridge(),"SourcePhysicsBlend"));
     for(int i=0;i<bones.Length;i++){
      var r=bones[i].localRotation;var p=bones[i].localPosition;var change=r*Quaternion.Inverse(previous[i]);float a=Quaternion.Angle(r,previous[i]);if(a>angle){angle=a;worst=i;}
      acceleration=Mathf.Max(acceleration,Quaternion.Angle(change,delta[i]));distance=Mathf.Max(distance,Vector3.Distance(p,positions[i]));
      writer.Write(p.x);writer.Write(p.y);writer.Write(p.z);writer.Write(r.x);writer.Write(r.y);writer.Write(r.z);writer.Write(r.w);previous[i]=r;delta[i]=change;positions[i]=p;
     }
     rows.Add(f+","+F(Time.unscaledTime)+","+F(Time.unscaledDeltaTime)+","+F((float)Field(Bridge(),"SourcePhysicsBlend"))+","+F(angle)+","+F(acceleration)+","+F(distance)+","+worst+","+F((float)Field(Bridge(),"SourcePhysicsMaximumStrain"))+","+F(cc.animBody.GetCurrentAnimatorStateInfo(0).normalizedTime)+","+F(cc.animBody.speed));
     if(f==300){CaptureView(dir,names[phase],35,0,false);CollisionQuality42(dir,names[phase]);var cloth=Field(Bridge(),"cloth");var group=cloth.GetType().GetProperty("GroupCount");File.WriteAllText(Path.Combine(dir,"groups.txt"),group==null?"1":group.GetValue(cloth,null).ToString());}
    }
    File.WriteAllBytes(Path.Combine(dir,names[phase]+".bin"),stream.ToArray());
   }
   File.WriteAllLines(Path.Combine(dir,names[phase]+".csv"),rows.ToArray());
  }owned.objectInfo.changeAmount.rot=Vector3.zero;cc.animBody.speed=1;
  var fast=FastCollisionMotion42(dir);while(fast.MoveNext())yield return fast.Current;
 }
}
