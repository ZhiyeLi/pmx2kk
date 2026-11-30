using System;
using System.Reflection;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
namespace PMX2KK {
 public sealed class PhysicsRadii35:MonoBehaviour {
  public Dictionary<Transform,float> WorldRadii,BendLimits;public object[] Particles;public Transform[] Bones;public int[] Parents;
  public Vector3[] Points,Before,RestPoints,RestLocal,RenderedPoints;public float[] Lengths;
  public Matrix4x4 LastFrame;public bool HasFrame,HasVelocity;public Vector3 FrameVelocity;public int Resets;public float Reach,FrameMove,FrameAngle,PredictionError;
  // Generated chains are simulated relative to their moving attachment.
  // Carry both Verlet states through its rigid motion; apply acceleration,
  // not world-space velocity drag, as the inertial input at each fixed step.
  public Vector3[] PreviousRest,RestVelocity,FrameAcceleration;public float FrameDeltaTime;public float[] InertiaResponse,DriveBudget;
  public int TotalColliderCount,CandidateCount,PairTests,Contacts,Iterations,Reselections;public float ResidualPenetration,ResidualLength;
  internal List<DynamicBoneCollider> AllColliders,Nearby=new List<DynamicBoneCollider>();
  internal CollisionShape42[] Shapes;internal int[] Candidates;internal Vector3[] Best,Unconstrained,IncomingVelocity;internal float[] Radii;
  internal Vector3 RegionMin,RegionMax;internal float Margin,Tolerance;
  public void RefreshRest(){if(RestLocal==null)return;var matrix=transform.localToWorldMatrix;for(int i=0;i<RestLocal.Length;i++){RestPoints[i]=matrix.MultiplyPoint3x4(RestLocal[i]);if(Parents[i]>=0)Lengths[i]=Vector3.Distance(RestPoints[i],RestPoints[Parents[i]]);}}
 }
 public static class PhysicsContact35 {
  static readonly BindingFlags Flags=BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public;
  static readonly FieldInfo Particles=typeof(DynamicBone).GetField("m_Particles",Flags),ObjectPrevious=typeof(DynamicBone).GetField("m_ObjectPrevPosition",Flags),ObjectMove=typeof(DynamicBone).GetField("m_ObjectMove",Flags);
  static FieldInfo Position,Previous,Parent,TransformField,Radius,Stiffness,Damping,Elasticity,Inert;
  static void Fields(object particle){if(Position!=null)return;var type=particle.GetType();Position=type.GetField("m_Position",Flags);Previous=type.GetField("m_PrevPosition",Flags);Parent=type.GetField("m_ParentIndex",Flags);TransformField=type.GetField("m_Transform",Flags);Radius=type.GetField("m_Radius",Flags);Stiffness=type.GetField("m_Stiffness",Flags);Damping=type.GetField("m_Damping",Flags);Elasticity=type.GetField("m_Elasticity",Flags);Inert=type.GetField("m_Inert",Flags);}
  public static void AfterSetup(DynamicBone __instance){
   var data=__instance.GetComponent<PhysicsRadii35>();if(data==null||data.WorldRadii==null)return;var list=Particles.GetValue(__instance) as IList;if(list==null||list.Count==0)return;Fields(list[0]);int n=list.Count;
   data.Particles=new object[n];data.Bones=new Transform[n];data.Parents=new int[n];data.Points=new Vector3[n];data.Before=new Vector3[n];data.RestPoints=new Vector3[n];data.Lengths=new float[n];data.Radii=new float[n];data.Best=new Vector3[n];data.Unconstrained=new Vector3[n];data.IncomingVelocity=new Vector3[n];data.HasFrame=data.HasVelocity=false;
   data.PreviousRest=new Vector3[n];data.RestVelocity=new Vector3[n];data.FrameAcceleration=new Vector3[n];data.InertiaResponse=new float[n];data.DriveBudget=new float[n];
   float scale=Mathf.Max(Mathf.Abs(__instance.transform.lossyScale.x),1e-6f);
   for(int i=0;i<n;i++){var p=list[i];data.Particles[i]=p;data.Bones[i]=(Transform)TransformField.GetValue(p);data.Parents[i]=(int)Parent.GetValue(p);float radius;if(data.Bones[i]!=null&&data.WorldRadii.TryGetValue(data.Bones[i],out radius))Radius.SetValue(p,radius/scale);float angle;int parent=data.Parents[i];if(parent>=0&&data.BendLimits!=null&&data.BendLimits.TryGetValue(data.Bones[parent],out angle))Stiffness.SetValue(p,Mathf.Max((float)Stiffness.GetValue(p),1-Mathf.Sin(Mathf.Clamp(angle,0,Mathf.PI)*.5f)));}
   // Critical damping for native Verlet followed by elastic projection:
   // x[n+1]=(1-e)*((2-d)*x[n]-(1-d)*x[n-1]).
   // Do not harden the spring or freeze a chain; remove its free ringing.
   for(int i=1;i<n;i++){
    float elasticity=Mathf.Clamp01((float)Elasticity.GetValue(data.Particles[i]));
    Damping.SetValue(data.Particles[i],Mathf.Max((float)Damping.GetValue(data.Particles[i]),CriticalDamping(elasticity)));data.InertiaResponse[i]=1-Mathf.Clamp01((float)Inert.GetValue(data.Particles[i]));
    float angle;int parent=data.Parents[i];if(data.BendLimits==null||data.Bones[parent]==null||!data.BendLimits.TryGetValue(data.Bones[parent],out angle)||angle<0)angle=2*Mathf.Asin(1-Mathf.Clamp01((float)Stiffness.GetValue(data.Particles[i])));
    // The approximation has no PMX angular spring/inertia tensor. Reserve
    // most of the joint range for real contact, not character-motion drag.
    // A smooth force budget limits only imposed inertia, never skin poses.
    // From elastic equilibrium x=(1-e)*force/e, use 10% of the source cone.
    data.DriveBudget[i]=2*Mathf.Sin(Mathf.Clamp(angle,0,Mathf.PI)*.05f)*elasticity/Mathf.Max(1-elasticity,1e-5f);
   }
   if(data.RestLocal==null||data.RestLocal.Length!=n){data.RestLocal=new Vector3[n];var inverse=data.transform.worldToLocalMatrix;for(int i=0;i<n;i++)data.RestLocal[i]=inverse.MultiplyPoint3x4((Vector3)Position.GetValue(data.Particles[i]));}data.RefreshRest();SetColliders(__instance,data);
  }
  static void SetColliders(DynamicBone db,PhysicsRadii35 data){if(data.AllColliders!=null&&db.m_Colliders==data.Nearby)return;data.AllColliders=new List<DynamicBoneCollider>(db.m_Colliders??new List<DynamicBoneCollider>());data.Shapes=new CollisionShape42[data.AllColliders.Count];data.Candidates=new int[data.AllColliders.Count];data.TotalColliderCount=data.AllColliders.Count;}
  static void Select(PhysicsRadii35 data,Vector3 min,Vector3 max){data.RegionMin=min;data.RegionMax=max;data.CandidateCount=0;data.Nearby.Clear();for(int j=0;j<data.Shapes.Length;j++)if(data.Shapes[j].Intersects(min,max)){data.Candidates[data.CandidateCount++]=j;data.Nearby.Add(data.AllColliders[j]);}}
  static void Include(ref Vector3 min,ref Vector3 max,Vector3 point){min=Vector3.Min(min,point);max=Vector3.Max(max,point);}
  static void EnsureRegion(PhysicsRadii35 data){
   var min=data.Points[0];var max=min;for(int i=1;i<data.Points.Length;i++)Include(ref min,ref max,data.Points[i]);var radius=Vector3.one*data.Margin;min-=radius;max+=radius;
   if(min.x<data.RegionMin.x||min.y<data.RegionMin.y||min.z<data.RegionMin.z||max.x>data.RegionMax.x||max.y>data.RegionMax.y||max.z>data.RegionMax.z){data.Reselections++;Select(data,Vector3.Min(min,data.RegionMin),Vector3.Max(max,data.RegionMax));}
  }
  public static void BeforeSimulate(DynamicBone __instance){
   var data=__instance.GetComponent<PhysicsRadii35>();if(data==null||data.Particles==null)return;var frame=__instance.transform.localToWorldMatrix;data.RefreshRest();float reach=0;
   for(int i=0;i<data.Particles.Length;i++)reach=Mathf.Max(reach,Vector3.Distance(data.RestPoints[0],data.RestPoints[i]));data.Reach=reach;
   float dt=Mathf.Max(Time.deltaTime,.001f);bool reset=false,hadVelocity=data.HasVelocity;
   if(data.HasFrame){var a=Quaternion.LookRotation(data.LastFrame.GetColumn(2),data.LastFrame.GetColumn(1));var b=Quaternion.LookRotation(frame.GetColumn(2),frame.GetColumn(1));var move=(Vector3)frame.GetColumn(3)-(Vector3)data.LastFrame.GetColumn(3);data.FrameAngle=Quaternion.Angle(a,b);data.FrameMove=move.magnitude;data.PredictionError=(move-data.FrameVelocity*dt).magnitude;float tolerance=Mathf.Max(.05f,reach*.35f);bool teleport=data.FrameMove>tolerance&&(!data.HasVelocity||data.PredictionError>tolerance);data.FrameVelocity=move/dt;data.HasVelocity=true;reset=data.FrameAngle>25f||teleport;
    var transport=frame*data.LastFrame.inverse;
    for(int i=0;i<data.Particles.Length;i++){
     var velocity=(data.RestPoints[i]-data.PreviousRest[i])/dt;
     data.FrameAcceleration[i]=hadVelocity&&!reset?(velocity-data.RestVelocity[i])/(.5f*(dt+data.FrameDeltaTime)):Vector3.zero;
     data.RestVelocity[i]=velocity;
     if(reset){Position.SetValue(data.Particles[i],data.RestPoints[i]);Previous.SetValue(data.Particles[i],data.RestPoints[i]);}
     else{Position.SetValue(data.Particles[i],transport.MultiplyPoint3x4((Vector3)Position.GetValue(data.Particles[i])));Previous.SetValue(data.Particles[i],transport.MultiplyPoint3x4((Vector3)Previous.GetValue(data.Particles[i])));}
    }if(reset){data.Resets++;data.HasVelocity=false;}
   }
   Array.Copy(data.RestPoints,data.PreviousRest,data.RestPoints.Length);data.FrameDeltaTime=dt;
   // Native object-move compensation would apply the same transport twice.
   ObjectPrevious.SetValue(__instance,__instance.transform.position);ObjectMove.SetValue(__instance,Vector3.zero);
   data.LastFrame=frame;data.HasFrame=true;SetColliders(__instance,data);float scale=Mathf.Abs(__instance.transform.lossyScale.x),maxRadius=0;var min=data.RestPoints[0];var max=min;
   // Cover previous particles and the new animated rest; reselect if any
   // native or corrective movement leaves this conservative swept region.
   for(int i=0;i<data.Particles.Length;i++){data.Radii[i]=(float)Radius.GetValue(data.Particles[i])*scale;maxRadius=Mathf.Max(maxRadius,data.Radii[i]);Include(ref min,ref max,(Vector3)Position.GetValue(data.Particles[i]));Include(ref min,ref max,(Vector3)Previous.GetValue(data.Particles[i]));Include(ref min,ref max,data.RestPoints[i]);if(data.RenderedPoints!=null&&data.RenderedPoints.Length==data.Particles.Length)Include(ref min,ref max,data.RenderedPoints[i]);}
   data.Margin=maxRadius+Mathf.Max(.001f,reach*.03f);data.Tolerance=Mathf.Max(1e-5f,maxRadius*.002f);for(int j=0;j<data.Shapes.Length;j++)data.Shapes[j].Read(data.AllColliders[j]);Select(data,min-Vector3.one*data.Margin,max+Vector3.one*data.Margin);__instance.m_Colliders=data.Nearby;
  }
  public static void JointPass(PhysicsRadii35 data){
   for(int i=1;i<data.Points.Length;i++){int p=data.Parents[i];if(p<0)continue;var expected=data.RestPoints[i]-data.RestPoints[p];float angle;var delta=data.Points[i]-data.Points[p];
    if(data.BendLimits!=null&&data.Bones[p]!=null&&data.BendLimits.TryGetValue(data.Bones[p],out angle)&&angle>=0){int pp=data.Parents[p];if(pp>=0){var from=data.RestPoints[p]-data.RestPoints[pp];var to=data.Points[p]-data.Points[pp];if(from.sqrMagnitude>1e-12f&&to.sqrMagnitude>1e-12f)expected=Quaternion.FromToRotation(from,to)*expected;}delta=Vector3.RotateTowards(expected,delta,angle,0);}
    if(delta.sqrMagnitude<1e-12f)delta=expected;data.Points[i]=data.Points[p]+delta.normalized*data.Lengths[i];
   }
  }
  static void LengthPass(PhysicsRadii35 data,bool reverse){for(int k=1;k<data.Points.Length;k++){int i=reverse?data.Points.Length-k:k,p=data.Parents[i];if(p<0)continue;var delta=data.Points[i]-data.Points[p];float length=delta.magnitude;if(length<1e-8f)continue;var correction=delta*((length-data.Lengths[i])/length);if(data.Parents[p]<0)data.Points[i]-=correction;else{data.Points[i]-=correction*.5f;data.Points[p]+=correction*.5f;}}}
  static float Measure(PhysicsRadii35 data){
   EnsureRegion(data);float penetration=0,length=0;for(int i=1;i<data.Points.Length;i++){int parent=data.Parents[i];if(parent>=0)length=Mathf.Max(length,Mathf.Abs(Vector3.Distance(data.Points[i],data.Points[parent])-data.Lengths[i]));for(int k=0;k<data.CandidateCount;k++){data.PairTests++;penetration=Mathf.Max(penetration,data.Shapes[data.Candidates[k]].Penetration(data.Points[i],data.Radii[i]));}}
   data.ResidualPenetration=penetration;data.ResidualLength=length;return Mathf.Max(penetration,length);
  }
  public static Vector3 ConstrainedVelocity(Vector3 velocity,Vector3 correction){float squared=correction.sqrMagnitude;if(squared>1e-16f){float blocked=Vector3.Dot(velocity,correction);if(blocked<0)velocity-=correction*(blocked/squared);}return velocity;}
  public static float CriticalDamping(float elasticity){float s=Mathf.Sqrt(Mathf.Clamp01(elasticity));return 2*s/(1+s);}
  public static Vector3 BoundedDrive(Vector3 force,float budget){if(budget<=0)return Vector3.zero;return force*(budget/Mathf.Sqrt(budget*budget+force.sqrMagnitude));}
  public static void AfterNativeIntegration(DynamicBone __instance){
   var data=__instance.GetComponent<PhysicsRadii35>();if(data==null||data.FrameAcceleration==null)return;
   float step=__instance.m_UpdateRate>0?1/__instance.m_UpdateRate:Mathf.Min(Time.deltaTime,.05f);
   for(int i=1;i<data.Particles.Length;i++){
    var drive=BoundedDrive(data.FrameAcceleration[i]*(step*step*data.InertiaResponse[i]),data.Lengths[i]*data.DriveBudget[i]);
    Position.SetValue(data.Particles[i],(Vector3)Position.GetValue(data.Particles[i])-drive);
   }
  }
  // Native collision/length projection changes position within each fixed
  // substep. Its displacement is not a new inertial impulse for the next one.
  public static void BeforeNativeConstraints(DynamicBone __instance){var d=__instance.GetComponent<PhysicsRadii35>();if(d==null||d.Particles==null)return;for(int i=1;i<d.Particles.Length;i++){var p=d.Particles[i];d.Unconstrained[i]=(Vector3)Position.GetValue(p);d.IncomingVelocity[i]=d.Unconstrained[i]-(Vector3)Previous.GetValue(p);}}
  public static void AfterNativeConstraints(DynamicBone __instance){var d=__instance.GetComponent<PhysicsRadii35>();if(d==null||d.Particles==null)return;for(int i=1;i<d.Particles.Length;i++){var p=d.Particles[i];var current=(Vector3)Position.GetValue(p);var correction=current-d.Unconstrained[i];if(correction.sqrMagnitude<1e-16f)continue;Previous.SetValue(p,current-ConstrainedVelocity(d.IncomingVelocity[i],correction));}}
  public static void BeforeApply(DynamicBone __instance){
   var data=__instance.GetComponent<PhysicsRadii35>();if(data==null||data.Particles==null||data.Particles.Length<2||!data.HasFrame)return;data.PairTests=data.Contacts=data.Iterations=data.Reselections=0;for(int i=0;i<data.Particles.Length;i++)data.Before[i]=data.Points[i]=(Vector3)Position.GetValue(data.Particles[i]);
   // Most native results need no second collision solve. Keep the best pose
   // and stop stalled/conflicting constraints instead of exhausting the cap.
   JointPass(data);float best=Measure(data);Array.Copy(data.Points,data.Best,data.Points.Length);int stalled=0;
   for(int iteration=0;best>data.Tolerance&&iteration<12;iteration++){
    data.Iterations++;EnsureRegion(data);for(int i=1;i<data.Points.Length;i++)for(int k=0;k<data.CandidateCount;k++){data.PairTests++;if(data.Shapes[data.Candidates[k]].Project(ref data.Points[i],data.Radii[i])>data.Tolerance)data.Contacts++;}
    LengthPass(data,true);LengthPass(data,false);JointPass(data);float error=Measure(data);if(error<best){float improvement=best-error;best=error;Array.Copy(data.Points,data.Best,data.Points.Length);stalled=improvement>data.Tolerance*.25f?0:stalled+1;}else stalled++;if(stalled>=2)break;
   }
   Array.Copy(data.Best,data.Points,data.Points.Length);Measure(data);for(int i=1;i<data.Points.Length;i++){var particle=data.Particles[i];var delta=data.Points[i]-data.Before[i];if(delta.sqrMagnitude<1e-18f)continue;var velocity=ConstrainedVelocity(data.Before[i]-(Vector3)Previous.GetValue(particle),delta);Position.SetValue(particle,data.Points[i]);Previous.SetValue(particle,data.Points[i]-velocity);}
  }
 }
}
