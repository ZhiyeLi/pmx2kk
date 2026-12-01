using System;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
namespace PMX2KK {
 // Resolve the loaded ABMX implementation, not a compile-time assembly identity.
 // Validate the full interface before installing any ABMX hooks.
 public static class AbmxCompatibility50 {
  const BindingFlags BF=BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.Static;
  public static Type Controller;
  public static MethodInfo LateUpdate,Reset,Apply;
  static MethodInfo all,get;
  static PropertyInfo name,location,transform;
  static FieldInfo scale;
  static int body;
  public static string Initialize(){
   var candidates=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("KKABMX.Core.BoneController",false)).Where(t=>t!=null).ToArray();
   if(candidates.Length!=1)throw new InvalidOperationException("PMX2KK requires exactly one loaded ABMX implementation; found "+candidates.Length+". Install the dependencies matching your game; do not copy KK DLLs into KKS.");
   var c=candidates[0];var m=c.Assembly.GetType("KKABMX.Core.BoneModifier",true);var d=c.Assembly.GetType("KKABMX.Core.BoneModifierData",true);var l=c.Assembly.GetType("KKABMX.Core.BoneLocation",true);
   all=c.GetMethod("GetAllModifiers",BF,null,Type.EmptyTypes,null);LateUpdate=c.GetMethod("LateUpdate",BF);Reset=c.GetMethod("HandleDynamicBoneModifiers",BF,null,new[]{m},null);
   Apply=m.GetMethods(BF).SingleOrDefault(x=>x.Name=="Apply");get=m.GetMethods(BF).SingleOrDefault(x=>x.Name=="GetModifier"&&x.GetParameters().Length==1);
   name=m.GetProperty("BoneName",BF);location=m.GetProperty("BoneLocation",BF);transform=m.GetProperty("BoneTransform",BF);scale=d.GetField("ScaleModifier",BF);
   if(all==null||LateUpdate==null||Reset==null||Apply==null||get==null||name==null||location==null||transform==null||scale==null||scale.FieldType!=typeof(Vector3)||!get.GetParameters()[0].ParameterType.IsEnum
      ||!typeof(Component).IsAssignableFrom(c)||!typeof(IEnumerable).IsAssignableFrom(all.ReturnType)||all.IsStatic||LateUpdate.IsStatic||!Reset.IsStatic||Apply.IsStatic||get.IsStatic||get.ReturnType!=d||name.PropertyType!=typeof(string)||location.PropertyType!=l||transform.PropertyType!=typeof(Transform))
    throw new NotSupportedException("Unsupported ABMX interface: "+c.Assembly.FullName);
   body=Convert.ToInt32(Enum.Parse(l,"BodyTop"));Controller=c;
   return c.Assembly.FullName;
  }
  public static Transform Bone(object modifier){return modifier==null?null:transform.GetValue(modifier,null) as Transform;}
  public static Dictionary<string,Vector3> Scales(Component controller,int coordinate){
   if(controller==null)throw new InvalidOperationException("ABMX is loaded but this character has no BoneController. Check ABMX / KKAPI initialization and card loading errors.");
   var result=new Dictionary<string,Vector3>();var outfit=Enum.ToObject(get.GetParameters()[0].ParameterType,coordinate);
   foreach(var m in (IEnumerable)all.Invoke(controller,null)){
    if(Convert.ToInt32(location.GetValue(m,null))>body)continue;
    var key=(string)name.GetValue(m,null);if(result.ContainsKey(key))continue;
    var value=get.Invoke(m,new[]{outfit});result.Add(key,value==null?Vector3.one:(Vector3)scale.GetValue(value));
   }
   return result;
  }
 }
}
