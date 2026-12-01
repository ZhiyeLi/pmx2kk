using System;
using System.Linq;
using System.Collections;
using System.Reflection;
using BepInEx;
using HarmonyLib;
using UnityEngine;
namespace PMX2KK {
 [BepInPlugin("local.pmx2kk.sourceheadbridge","PMX2KK source head bone bridge","0.3.18")]
 [BepInDependency("KKABMX.Core",BepInDependency.DependencyFlags.SoftDependency)]
 public sealed class SourceHeadBridge:BaseUnityPlugin {
  const string Prefix="PMX2KK_BODY_";
  void Awake(){
   var harmony=new Harmony("local.pmx2kk.sourceheadbridge");
   try {
   harmony.Patch(typeof(SkinnedCollisionHelper).GetMethod("Init"),new HarmonyMethod(typeof(ContactSkin41).GetMethod("BeforeInit")));
   harmony.Patch(typeof(ChaControl).GetMethod("Reload"),new HarmonyMethod(typeof(SourceHeadBridge).GetMethod("BeforeReload",BindingFlags.NonPublic|BindingFlags.Static)));
   foreach(var name in new[]{"AssignedWeights","AssignedWeightsAndSetBounds"}){
    var method=typeof(AssignedAnotherWeights).GetMethods().Single(m=>m.Name==name);
    harmony.Patch(method,new HarmonyMethod(typeof(SourceHeadBridge).GetMethod("BeforeAssign",BindingFlags.NonPublic|BindingFlags.Static)));
   }
   harmony.Patch(typeof(ShapeHeadInfoFemale).GetMethod("Update"),null,new HarmonyMethod(typeof(SourceHeadBridge).GetMethod("AfterNativeHeadUpdate",BindingFlags.NonPublic|BindingFlags.Static)));
   Logger.LogInfo("PMX2KK core head bindings ready; Unity="+Application.unityVersion);
   }catch(Exception ex){Unpatch(harmony);Logger.LogError("PMX2KK core initialization failed: "+ex);enabled=false;return;}
   var motion=new Harmony("local.pmx2kk.sourceheadbridge.motion");
   try {
   Logger.LogInfo("PMX2KK ABMX resolved: "+AbmxCompatibility50.Initialize());
   NativeMotion39.Patch(motion);RuntimeCompatibility41.Patch(motion);
   motion.Patch(typeof(DynamicBone).GetMethod("SetupParticles",BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public),null,new HarmonyMethod(typeof(PhysicsContact35).GetMethod("AfterSetup")));
   motion.Patch(typeof(DynamicBone).GetMethod("UpdateDynamicBones",BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public),new HarmonyMethod(typeof(PhysicsContact35).GetMethod("BeforeSimulate")));
   motion.Patch(typeof(DynamicBone).GetMethod("ApplyParticlesToTransforms",BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public),new HarmonyMethod(typeof(PhysicsContact35).GetMethod("BeforeApply")));
   motion.Patch(typeof(DynamicBone).GetMethod("UpdateParticles2",BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public),new HarmonyMethod(typeof(PhysicsContact35).GetMethod("BeforeNativeConstraints")),new HarmonyMethod(typeof(PhysicsContact35).GetMethod("AfterNativeConstraints")));
   motion.Patch(typeof(DynamicBone).GetMethod("UpdateParticles1",BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public),null,new HarmonyMethod(typeof(PhysicsContact35).GetMethod("AfterNativeIntegration")));
   integrationReady=true;
   }catch(Exception ex){Unpatch(motion);Logger.LogError("PMX2KK motion integration unavailable; core head bindings remain active. "+ex);}
   Logger.LogInfo("Source head bridge 0.3.18: named body bindings; stable source head basis after native shape refresh");
  }
  static void Unpatch(Harmony h){foreach(var method in h.GetPatchedMethods().ToArray())h.Unpatch(method,HarmonyPatchType.All,h.Id);}
  static void BeforeReload(ChaControl __instance){var bridge=__instance.GetComponent<Integration35>();if(bridge!=null)bridge.SuspendForReload();}
  bool integrationReady;
  float nextScan;
  void Update(){if(!integrationReady)return;if(Time.unscaledTime<nextScan)return;nextScan=Time.unscaledTime+.5f;foreach(var cc in UnityEngine.Object.FindObjectsOfType<ChaControl>()){var face=cc.rendFace as SkinnedMeshRenderer;if(face!=null&&face.sharedMesh!=null&&(face.sharedMesh.name.StartsWith("PMX2KK_SourceHead_035__")||face.sharedMesh.name.StartsWith("PMX2KK_SourceHead_036__"))&&cc.GetComponent<Integration35>()==null)cc.gameObject.AddComponent<Integration35>();}}
  static readonly FieldInfo HeadBones=typeof(ShapeInfoBase).GetField("dictDst",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);
  static void AfterNativeHeadUpdate(ShapeHeadInfoFemale __instance){
   // Native Update (also called directly by ABMX) compensates body ancestry.
   // SOURCE eyes/hair already share the measured source head transform.
   var bones=HeadBones.GetValue(__instance) as IDictionary;
   if(bones==null||!bones.Contains(0)||bones[0]==null)return;
   var info=bones[0];var field=info.GetType().GetField("trfBone",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);
   var basis=field==null?null:field.GetValue(info) as Transform;
   if(basis==null||basis.name!="cf_J_FaceBase")return;
   var character=basis.GetComponentInParent<ChaControl>();if(character==null)return;
   var face=character.rendFace as SkinnedMeshRenderer;
   if(face==null||face.sharedMesh==null)return;
   var name=face.sharedMesh.name;if(name!="PMX2KK_SourceHead_034"&&name!="PMX2KK_SourceHead_034 (Instance)"&&!name.StartsWith("PMX2KK_SourceHead_035__")&&!name.StartsWith("PMX2KK_SourceHead_036__"))return;
   basis.localScale=Vector3.one;
  }
  static void BeforeAssign(AssignedAnotherWeights __instance,GameObject __0){
   if(__0==null)return;
   var faces=__0.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.sharedMesh!=null&&(r.sharedMesh.name=="PMX2KK_SourceHead_032"||r.sharedMesh.name=="PMX2KK_SourceHead_034"||(r.sharedMesh.name.StartsWith("PMX2KK_SourceHead_035__")||r.sharedMesh.name.StartsWith("PMX2KK_SourceHead_036__")))).ToArray();
   if(faces.Length==0)return;
   var character=__0.GetComponentInParent<ChaControl>();
   if(character==null||character.objBodyBone==null)throw new InvalidOperationException("PMX2KK source head has no owning character/body rig");
   var bones=character.objBodyBone.GetComponentsInChildren<Transform>(true).GroupBy(t=>t.name).ToDictionary(g=>g.Key,g=>g.First());
   foreach(var face in faces)foreach(var bone in face.bones){
    if(bone==null)continue;
    bool proxy=bone.name.StartsWith(Prefix,StringComparison.Ordinal);
    if(!proxy&&!bone.name.StartsWith("cf_j_",StringComparison.Ordinal))continue;
    string targetName=proxy?bone.name.Substring(Prefix.Length):bone.name;
    Transform target;if(!bones.TryGetValue(targetName,out target))throw new InvalidOperationException("PMX2KK body bone missing: "+bone.name);
    __instance.dictBone[bone.name]=target.gameObject;__instance.dictBone[targetName]=target.gameObject;
   }
  }
 }
}


