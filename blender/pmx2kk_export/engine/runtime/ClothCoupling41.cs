using System.Collections.Generic;
using UnityEngine;

namespace PMX2KK {
 // Historical class name retained for runtime/profiling compatibility.
 // Smooth generated secondary bones in their own parent frame only.
 // No cloth grouping, shape clamp, proxy skin bone or native pose filtering.
 public sealed class ClothCoupling41 {
  class Bone {
   public Transform t;
   public Vector3 target,filtered,input;
   public Quaternion targetRotation,filteredRotation,inputRotation;
  }
  readonly List<Bone> bones=new List<Bone>();
  readonly List<PhysicsRadii35> chains=new List<PhysicsRadii35>();
  // Legacy diagnostics: no mesh edges tested; -1 means strain unmeasured.
  public int LinkCount {get{return 0;}}
  public int GroupCount {get{return chains.Count;}}
  public float Blend=1,MaximumStrain=-1;
  public int Tests,SkinnedVertices,Passes;
  public int FilteredBones {get{return bones.Count;}}

  public ClothCoupling41(IEnumerable<DynamicBone> dynamics){
   var seen=new HashSet<Transform>();
   foreach(var db in dynamics){
    var data=db.GetComponent<PhysicsRadii35>();
    if(data==null||data.Bones==null)continue;
    chains.Add(data);
    foreach(var t in data.Bones)if(t!=null&&seen.Add(t))
     bones.Add(new Bone{t=t,target=t.localPosition,filtered=t.localPosition,
      targetRotation=t.localRotation,filteredRotation=t.localRotation});
   }
  }

  public void Update(){
   // Snapshot all local poses before modifying any parent. World-space
   // filtering would delay head/arm following when the body moves quickly.
   foreach(var bone in bones)if(bone.t!=null){
    bone.input=bone.t.localPosition;
    bone.inputRotation=bone.t.localRotation;
   }
   float follow=1-Mathf.Exp(-Mathf.Min(Time.deltaTime,.1f)/.04f);
   foreach(var bone in bones)if(bone.t!=null){
    bone.target=Vector3.Lerp(bone.target,bone.input,follow);
    bone.targetRotation=Quaternion.Slerp(bone.targetRotation,bone.inputRotation,follow);
    bone.filtered=Vector3.Lerp(bone.filtered,bone.target,follow);
    bone.filteredRotation=Quaternion.Slerp(bone.filteredRotation,bone.targetRotation,follow);
    bone.t.localPosition=bone.filtered;
    bone.t.localRotation=bone.filteredRotation;
   }
   // Display smoothing must not become an extra physical impulse.
   // Keep solver history unchanged, including its collision projection.
   foreach(var data in chains){
    if(data.RenderedPoints==null||data.RenderedPoints.Length!=data.Bones.Length)
     data.RenderedPoints=new Vector3[data.Bones.Length];
    for(int i=0;i<data.Bones.Length;i++)
     data.RenderedPoints[i]=data.Bones[i]==null?data.Points[i]:data.Bones[i].position;
   }
  }
 }
}
