using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using UnityEngine;
namespace PMX2KK {
 // Performancer's sleep detector observes root positions/force, but not our
 // rebased reference transforms. Wake only owned solvers through its existing
 // wake queue; retain its normal bookkeeping and other plugins' FK/IK choices.
 public static class RuntimeCompatibility41 {
  static IDictionary wake;static bool resolved;
  static readonly BindingFlags BF=BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Static|BindingFlags.Instance;
  public static void Patch(Harmony harmony){
   var prefix=new HarmonyMethod(typeof(RuntimeCompatibility41).GetMethod("BeforeLateUpdate")){priority=Priority.First};
   harmony.Patch(typeof(DynamicBone).GetMethod("LateUpdate",BF),prefix);
   harmony.Patch(typeof(DynamicBone_Ver02).GetMethod("LateUpdate",BF),prefix);
  }
  public static void BeforeLateUpdate(MonoBehaviour __instance){
   if(!__instance.enabled||!__instance.gameObject.activeInHierarchy)return;
   var native=__instance as DynamicBone_Ver02;
   bool owned=native!=null?NativeMotion39.Owns(native):__instance.GetComponent<PhysicsRadii35>()!=null;
   if(!owned)return;
   if(!resolved){resolved=true;var type=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Performancer.HookPatch+Hooks",false)).FirstOrDefault(t=>t!=null);var field=type==null?null:type.GetField("dicDynBonesToUpdate",BF);if(field!=null)wake=field.GetValue(null) as IDictionary;}
   if(wake!=null){wake[__instance]=2;var cc=__instance.GetComponentInParent<ChaControl>();var owner=cc==null?null:cc.GetComponent<Integration35>();if(owner!=null)owner.PhysicsWakeups++;}
  }
 }
}
