using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using UnityEngine;
using KKABMX.Core;
namespace PMX2KK {
 [Serializable] public class RestModifier39 {public string name;public float[] scale;}
 // The generated rest surface belongs to the card; each frame's displacement,
 // rotation and squash belong to KK's native solver, not to ABMX's rest override.
 public sealed class NativeMotion39:IDisposable {
  static readonly BindingFlags BF=BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic;
  static readonly FieldInfo Particles=typeof(DynamicBone_Ver02).GetField("Particles",BF);
  static readonly FieldInfo EyeRest=typeof(EyeObject).GetField("origRotation",BF);
  static readonly Dictionary<Transform,NativeMotion39> driven=new Dictionary<Transform,NativeMotion39>();
  static readonly Dictionary<DynamicBone_Ver02,NativeMotion39> solvers=new Dictionary<DynamicBone_Ver02,NativeMotion39>();
  static readonly Dictionary<EyeLookCalc,NativeMotion39> eyes=new Dictionary<EyeLookCalc,NativeMotion39>();
  class Rest {public Vector3 position,scale;public Quaternion rotation;}
  class Gaze {public Transform target;public EyeObject source;public Quaternion rest,sourceRest;}
  class ScaleRest {public Transform bone;public Vector3 value,modifier;}
  readonly List<ScaleRest> scales=new List<ScaleRest>();BoneController controller;ChaControl character;int modifierFrame=-1;Dictionary<string,BoneModifier> modifiers;
  class SavedParticle {public DynamicBone_Ver02.Particle particle;public Vector3 position,scale,local;}readonly List<SavedParticle> savedParticles=new List<SavedParticle>();
  readonly Integration35 owner;readonly Dictionary<Transform,Rest> rest=new Dictionary<Transform,Rest>();
  readonly Dictionary<Transform,Rest> referenceRest=new Dictionary<Transform,Rest>();
  readonly List<DynamicBone_Ver02> native=new List<DynamicBone_Ver02>();readonly List<Gaze> gaze=new List<Gaze>();EyeLookCalc eye;int eyeBindings;
  readonly Dictionary<DynamicBone_Ver02,Matrix4x4> lastFrames=new Dictionary<DynamicBone_Ver02,Matrix4x4>();
  public int BodyBones {get{return rest.Count;}}public int EyeBones {get{return eyeBindings;}}public int ScaleBones {get{return scales.Count;}}
  public static void Patch(Harmony h){
   h.Patch(typeof(ExpressionBone).GetMethod("LateUpdate",BF),null,new HarmonyMethod(typeof(NativeMotion39).GetMethod("AfterExpression")));
   h.Patch(typeof(ChaControl).GetMethod("UpdateAlwaysShapeBody",BF),null,new HarmonyMethod(typeof(NativeMotion39).GetMethod("AfterShape")));
   h.Patch(typeof(BoneController).GetMethod("LateUpdate",BF),null,new HarmonyMethod(typeof(NativeMotion39).GetMethod("AfterABMX")));
   h.Patch(typeof(BoneController).GetMethod("HandleDynamicBoneModifiers",BindingFlags.Static|BindingFlags.NonPublic),new HarmonyMethod(typeof(NativeMotion39).GetMethod("AllowReset")));
   h.Patch(typeof(BoneModifier).GetMethod("Apply"),new HarmonyMethod(typeof(NativeMotion39).GetMethod("AllowApply")));
   h.Patch(typeof(DynamicBone_Ver02).GetMethod("InitTransforms",BF),null,new HarmonyMethod(typeof(NativeMotion39).GetMethod("AfterRest")));
   h.Patch(typeof(DynamicBone_Ver02).GetMethod("UpdateDynamicBones",BF),new HarmonyMethod(typeof(NativeMotion39).GetMethod("BeforeSimulate")));
   h.Patch(typeof(EyeLookCalc).GetMethod("EyeUpdateCalc"),null,new HarmonyMethod(typeof(NativeMotion39).GetMethod("AfterGaze")));
  }
  public static void AfterExpression(ExpressionBone __instance){var cc=__instance.GetComponentInParent<ChaControl>();if(cc!=null)AfterShape(cc);}
  public static void AfterShape(ChaControl __instance){var owner=__instance.GetComponent<Integration35>();if(owner!=null)owner.ApplyRestScales();}
  public static void AfterABMX(BoneController __instance){var owner=__instance.GetComponent<Integration35>();if(owner!=null)owner.ApplyRestScales();}
  static bool Controlled(Transform t){NativeMotion39 m;return t!=null&&driven.TryGetValue(t,out m)&&m.owner!=null&&m.owner.Ready;}
  public static bool Owns(DynamicBone_Ver02 db){NativeMotion39 m;return solvers.TryGetValue(db,out m)&&m.owner!=null&&m.owner.Ready;}
  public static bool AllowReset(BoneModifier modifier){return !Controlled(modifier.BoneTransform);}
  public static bool AllowApply(BoneModifier __instance){return !Controlled(__instance.BoneTransform);}
  public NativeMotion39(Integration35 owner,ChaControl cc){
   this.owner=owner;character=cc;controller=cc.GetComponent<BoneController>();var matrices=owner.Config.neutral.ToDictionary(x=>x.name,x=>Integration35.M(x.values));
   if(owner.Config.body.rebased)foreach(var db in cc.GetComponentsInChildren<DynamicBone_Ver02>(true)){
    foreach(var t in db.Bones){Matrix4x4 world,parent;if(t==null||t.parent==null||!matrices.TryGetValue(t.name,out world)||!matrices.TryGetValue(t.parent.name,out parent))continue;var local=parent.inverse*world;var value=new Rest{position=local.GetColumn(3),rotation=Quaternion.LookRotation(local.GetColumn(2),local.GetColumn(1)),scale=new Vector3(local.GetColumn(0).magnitude,local.GetColumn(1).magnitude,local.GetColumn(2).magnitude)};rest[t]=value;driven[t]=this;}
    if(db.Bones.Any(t=>t!=null&&rest.ContainsKey(t))){native.Add(db);solvers[db]=this;foreach(var p in ((IEnumerable)Particles.GetValue(db)).Cast<DynamicBone_Ver02.Particle>())savedParticles.Add(new SavedParticle{particle=p,position=p.InitLocalPosition,scale=p.InitLocalScale,local=p.LocalPosition});}
   }
   if(owner.Config.body.rebased)foreach(var t in cc.objBodyBone.GetComponentsInChildren<Transform>(true)){
    if(t.name=="cf_j_root"||rest.ContainsKey(t)||!(t.name.StartsWith("cf_j_")||t.name.StartsWith("cf_d_")||t.name.StartsWith("cf_s_")))continue;
    Matrix4x4 world,parent;if(t.parent==null||!matrices.TryGetValue(t.name,out world)||!matrices.TryGetValue(t.parent.name,out parent))continue;
    var m=parent.inverse*world;var generated=owner.Config.restModifiers==null?null:owner.Config.restModifiers.FirstOrDefault(x=>x.name==t.name);
    scales.Add(new ScaleRest{bone=t,value=new Vector3(m.GetColumn(0).magnitude,m.GetColumn(1).magnitude,m.GetColumn(2).magnitude),modifier=generated==null?ModifierScale(t.name):Integration35.V(generated.scale)});
   }
   foreach(var db in native)foreach(var p in ((IEnumerable)Particles.GetValue(db)).Cast<DynamicBone_Ver02.Particle>()){
    var t=p.refTrans;if(t==null||t==p.Transform||t.parent==null||referenceRest.ContainsKey(t))continue;Matrix4x4 world,parent;
    if(!matrices.TryGetValue(t.name,out world)||!matrices.TryGetValue(t.parent.name,out parent))continue;var local=parent.inverse*world;referenceRest[t]=new Rest{position=local.GetColumn(3),rotation=Quaternion.LookRotation(local.GetColumn(2),local.GetColumn(1)),scale=new Vector3(local.GetColumn(0).magnitude,local.GetColumn(1).magnitude,local.GetColumn(2).magnitude)};
   }
   eye=cc.eyeLookCtrl==null?null:cc.eyeLookCtrl.eyeLookScript;
   if(eye!=null){foreach(var o in eye.eyeObjs){string name=o.eyeLR==EYE_LR.EYE_L?"EyeTargetL":"EyeTargetR";var t=owner.Face.bones.FirstOrDefault(b=>b!=null&&b.name==name);if(t==null)continue;eyeBindings++;if(t.IsChildOf(o.eyeTransform))continue;gaze.Add(new Gaze{source=o,target=t,rest=t.localRotation,sourceRest=(Quaternion)EyeRest.GetValue(o)});}eyes[eye]=this;}
  }
  Vector3 ModifierScale(string name){if(controller==null)return Vector3.one;if(modifiers==null||modifierFrame!=Time.frameCount){modifierFrame=Time.frameCount;modifiers=controller.GetAllModifiers().Where(m=>m.BoneLocation<=BoneLocation.BodyTop).GroupBy(m=>m.BoneName).ToDictionary(g=>g.Key,g=>g.First());}BoneModifier entry;var v=modifiers.TryGetValue(name,out entry)?entry.GetModifier((ChaFileDefine.CoordinateType)character.fileStatus.coordinateType):null;return v==null?Vector3.one:v.ScaleModifier;}
  public void ApplyScales(){foreach(var row in scales){if(row.bone==null)continue;var current=ModifierScale(row.bone.name);var ratio=new Vector3(current.x/Mathf.Max(row.modifier.x,1e-6f),current.y/Mathf.Max(row.modifier.y,1e-6f),current.z/Mathf.Max(row.modifier.z,1e-6f));row.bone.localScale=Vector3.Scale(row.value,ratio);}}
  public void Initialize(){foreach(var db in native){Restore(db);db.ResetParticlesPosition();}if(eye!=null)UpdateGaze();}
  void Restore(DynamicBone_Ver02 db){
   var particles=((IEnumerable)Particles.GetValue(db)).Cast<DynamicBone_Ver02.Particle>().ToArray();
   foreach(var p in particles){Rest r;if(p.Transform==null||!rest.TryGetValue(p.Transform,out r))continue;var pos=r.position;var rot=r.rotation;var scale=r.scale;Rest reference;
    // Native interaction edits the *_01 reference transforms. Preserve its
    // delta around the fitted rest rather than overwriting it every frame.
    if(p.refTrans!=null&&p.refTrans!=p.Transform&&referenceRest.TryGetValue(p.refTrans,out reference)){
     pos+=p.refTrans.localPosition-reference.position;rot=p.refTrans.localRotation*Quaternion.Inverse(reference.rotation)*r.rotation;
     var s=p.refTrans.localScale;scale=Vector3.Scale(scale,new Vector3(s.x/Mathf.Max(reference.scale.x,1e-6f),s.y/Mathf.Max(reference.scale.y,1e-6f),s.z/Mathf.Max(reference.scale.z,1e-6f)));
    }p.Transform.localRotation=rot;p.Transform.localPosition=pos;p.Transform.localScale=scale;p.InitLocalPosition=pos;p.InitLocalScale=scale;
   }
   foreach(var p in particles)if(p.Transform!=null&&p.ParentIndex>=0&&particles[p.ParentIndex].Transform!=null)p.LocalPosition=particles[p.ParentIndex].Transform.InverseTransformPoint(p.Transform.position);
  }
  public static void AfterRest(DynamicBone_Ver02 __instance){NativeMotion39 m;if(solvers.TryGetValue(__instance,out m)&&m.owner!=null&&m.owner.Ready)m.Restore(__instance);}
  public static void BeforeSimulate(DynamicBone_Ver02 __instance){NativeMotion39 m;if(solvers.TryGetValue(__instance,out m)&&m.owner!=null&&m.owner.Ready)m.GuardDiscontinuity(__instance);}
  void GuardDiscontinuity(DynamicBone_Ver02 db){
   if(db.Root==null)return;var now=db.Root.localToWorldMatrix;Matrix4x4 old;
   if(lastFrames.TryGetValue(db,out old)){float reach=.001f;foreach(var t in db.Bones)if(t!=null)reach=Mathf.Max(reach,Vector3.Distance(t.position,db.Root.position));var a=Quaternion.LookRotation(old.GetColumn(2),old.GetColumn(1));var b=Quaternion.LookRotation(now.GetColumn(2),now.GetColumn(1));if(Quaternion.Angle(a,b)>25||Vector3.Distance(now.GetColumn(3),old.GetColumn(3))>reach*.5f){db.ResetParticlesPosition();owner.NativePhysicsResets++;}}
   lastFrames[db]=now;
  }
  public static void AfterGaze(EyeLookCalc __instance){NativeMotion39 m;if(eyes.TryGetValue(__instance,out m)&&m.owner!=null&&m.owner.Ready)m.UpdateGaze();}
  void UpdateGaze(){foreach(var g in gaze){if(g.target==null||g.source.eyeTransform==null)continue;var source=g.source.eyeTransform;var worldDelta=source.parent.rotation*source.localRotation*Quaternion.Inverse(g.sourceRest)*Quaternion.Inverse(source.parent.rotation);var parent=g.target.parent.rotation;g.target.localRotation=Quaternion.Inverse(parent)*worldDelta*parent*g.rest;}}
  public void Dispose(){foreach(var s in savedParticles){s.particle.InitLocalPosition=s.position;s.particle.InitLocalScale=s.scale;s.particle.LocalPosition=s.local;}savedParticles.Clear();foreach(var t in rest.Keys){NativeMotion39 m;if(driven.TryGetValue(t,out m)&&m==this)driven.Remove(t);}foreach(var db in native)solvers.Remove(db);if(eye!=null)eyes.Remove(eye);foreach(var g in gaze)if(g.target!=null)g.target.localRotation=g.rest;}
 }
}


