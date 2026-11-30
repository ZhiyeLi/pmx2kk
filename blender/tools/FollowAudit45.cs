using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using HarmonyLib;

public partial class RegressionProbe0310 {
 static object followOwner45;
 static Transform[] followSources45,followDisplayed45,followNative45;
 static Quaternion[] followRaw45,followNativeRotation45;
 static Vector3[] followNativePosition45,followNativeScale45;
 static float followNativeError45;
 static bool followHooked45;
 bool followRock45;Vector3 followRestPosition45;Quaternion followRestRotation45;float followStart45;
 class FollowPose45 {
  public Transform[] bones;public Vector3[] positions;public Quaternion[] rotations;
  public FollowPose45(Transform[] source){bones=source;positions=source.Select(t=>t.localPosition).ToArray();rotations=source.Select(t=>t.localRotation).ToArray();}
  public void Apply(){for(int i=0;i<bones.Length;i++){bones[i].localPosition=positions[i];bones[i].localRotation=rotations[i];}}
 }
 static FollowPose45 followPlayback45,followRestore45;
 void LateUpdate(){if(followPlayback45!=null){followRestore45=new FollowPose45(followPlayback45.bones);followPlayback45.Apply();}}
 static bool HeadFollow45(Transform t){while(t!=null){if(t.name=="cf_j_head"||t.name=="cf_s_head")return true;t=t.parent;}return false;}
 void DriveFollow45(){if(!followRock45||cc==null)return;float phase=(Time.time-followStart45)*Mathf.PI*1.3f;cc.transform.localPosition=followRestPosition45+new Vector3(0,0,.05f*Mathf.Sin(phase));cc.transform.localRotation=followRestRotation45*Quaternion.Euler(18*Mathf.Sin(phase),0,0);}
 static bool FollowBefore45(object __instance){
  if(!System.Object.ReferenceEquals(__instance,followOwner45))return true;
  if(followPlayback45!=null)return false;
  for(int i=0;i<followSources45.Length;i++)followRaw45[i]=followSources45[i].localRotation;
  for(int i=0;i<followNative45.Length;i++){var t=followNative45[i];followNativePosition45[i]=t.localPosition;followNativeRotation45[i]=t.localRotation;followNativeScale45[i]=t.localScale;}
  return true;
 }
 static void FollowAfter45(object __instance){
  if(!System.Object.ReferenceEquals(__instance,followOwner45)||followPlayback45!=null)return;
  for(int i=0;i<followNative45.Length;i++){var t=followNative45[i];followNativeError45=Mathf.Max(followNativeError45,Vector3.Distance(t.localPosition,followNativePosition45[i]),Vector3.Distance(t.localScale,followNativeScale45[i]),(new Vector4(t.localRotation.x,t.localRotation.y,t.localRotation.z,t.localRotation.w)-new Vector4(followNativeRotation45[i].x,followNativeRotation45[i].y,followNativeRotation45[i].z,followNativeRotation45[i].w)).magnitude);}
 }
 void FollowBindings45(string dir){
  var native=cc.objBodyBone.GetComponentsInChildren<Transform>(true).ToDictionary(t=>t.GetInstanceID(),t=>t);
  var rows=new List<string>();int incorrect=0;foreach(var r in cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.sharedMesh!=null&&(r.sharedMesh.name.StartsWith("PMX2KK_outfit")||r.sharedMesh.name.StartsWith("PMX2KK_hair")))){
   int proxies=r.bones.Count(t=>t.name.StartsWith("PMX2KK surface ")),direct=r.bones.Count(t=>native.ContainsKey(t.GetInstanceID())&&!t.name.StartsWith("PMX2KK "));incorrect+=r.bones.Count(t=>t.name.StartsWith("cf_")&&!native.ContainsKey(t.GetInstanceID()));
   rows.Add("{\"mesh\":"+S(r.sharedMesh.name)+",\"proxies\":"+proxies+",\"native_bones\":"+direct+"}");
  }File.WriteAllText(Path.Combine(dir,"bindings.json"),"{\"incorrect_native_references\":"+incorrect+",\"renderers\":["+String.Join(",",rows.ToArray())+"]}");if(incorrect>0)throw new Exception("Native skin bone reference detached");
 }
 void FollowSettings45(string dir){
  var rows=new List<string>();foreach(var d in cc.GetComponentsInChildren<DynamicBone>(true).Where(d=>d.GetComponent("PhysicsRadii35")!=null)){
   var data=d.GetComponent("PhysicsRadii35");var ps=(object[])Field(data,"Particles");
   rows.Add("{\"root\":"+S(d.m_Root.name)+",\"damping\":"+F(d.m_Damping)+",\"elasticity\":"+F(d.m_Elasticity)+",\"stiffness\":"+F(d.m_Stiffness)+",\"inert\":"+F(d.m_Inert)+",\"particles\":["+String.Join(",",ps.Select(p=>"{\"damping\":"+F((float)Field(p,"m_Damping"))+",\"elasticity\":"+F((float)Field(p,"m_Elasticity"))+",\"stiffness\":"+F((float)Field(p,"m_Stiffness"))+",\"inert\":"+F((float)Field(p,"m_Inert"))+"}").ToArray())+"]}");
  }File.WriteAllText(Path.Combine(dir,"solver-settings.json"),"["+String.Join(",",rows.ToArray())+"]");
 }
 void DampingContract45(string dir){
  var method=Bridge().GetType().Assembly.GetType("PMX2KK.PhysicsContact35").GetMethod("CriticalDamping");if(method==null)return;
  double worst=0;for(int i=1;i<=1000;i++){double e=i/1000.0,d=(float)method.Invoke(null,new object[]{(float)e}),x=1,previous=1;for(int step=0;step<600;step++){double next=(1-e)*((2-d)*x-(1-d)*previous);worst=Math.Max(worst,Math.Max(-next,next-x));if(next < -1e-5||next>x+1e-5)throw new Exception("Critical-damping release oscillated");previous=x;x=next;}}
  File.WriteAllText(Path.Combine(dir,"damping-contract.json"),"{\"spring_values\":1000,\"steps_each\":600,\"maximum_overshoot\":"+F((float)worst)+"}");
  var drive=Bridge().GetType().Assembly.GetType("PMX2KK.PhysicsContact35").GetMethod("BoundedDrive");if(drive==null)return;
  var random=new System.Random(45015);float scaleError=0;Func<float> sample=()=>((float)random.NextDouble()*2-1);
  for(int i=0;i<1000;i++){var input=new Vector3(sample(),sample(),sample());float budget=(float)random.NextDouble(),scale=Mathf.Pow(10,sample()*2);var output=(Vector3)drive.Invoke(null,new object[]{input,budget});var scaled=(Vector3)drive.Invoke(null,new object[]{input*scale,budget*scale});scaleError=Mathf.Max(scaleError,(output-scaled/scale).magnitude);if(output.magnitude>budget+1e-5f||output.sqrMagnitude>input.sqrMagnitude+1e-5f||Vector3.Dot(output,input)<-1e-5f)throw new Exception("Inertial drive contract failed");}
  var zero=(Vector3)drive.Invoke(null,new object[]{Vector3.one,0f});if(zero!=Vector3.zero||scaleError>1e-5f)throw new Exception("Scale-dependent inertial drive");
  File.WriteAllText(Path.Combine(dir,"drive-contract.json"),"{\"samples\":1000,\"maximum_scale_error\":"+F(scaleError)+",\"zero_budget_zero_drive\":true}");
 }
 IEnumerator FollowAudit45(string dir){
  shapeViews=true;followNativeError45=0;
  var bridge=Bridge();var cloth=Field(bridge,"cloth");
  if(!followHooked45){var type=cloth.GetType();var flags=System.Reflection.BindingFlags.Static|System.Reflection.BindingFlags.NonPublic;new Harmony("local.pmx2kk.follow045").Patch(type.GetMethod("Update"),new HarmonyMethod(typeof(RegressionProbe0310).GetMethod("FollowBefore45",flags)),new HarmonyMethod(typeof(RegressionProbe0310).GetMethod("FollowAfter45",flags)));followHooked45=true;}
  followSources45=cc.GetComponentsInChildren<Transform>(true).Where(t=>t.name.StartsWith("PMX2KK dynamic ")).ToArray();
  var all=cc.GetComponentsInChildren<Transform>(true);followDisplayed45=followSources45.Select(t=>all.FirstOrDefault(p=>p.name=="PMX2KK surface "+t.name)??t).ToArray();
  var headBones=followSources45.Where(HeadFollow45).ToArray();var headRest=headBones.Select(t=>t.localRotation).ToArray();
  followNative45=cc.objBodyBone.GetComponentsInChildren<Transform>(true).Where(t=>t.name.StartsWith("cf_")).ToArray();
  followRaw45=new Quaternion[followSources45.Length];followNativePosition45=new Vector3[followNative45.Length];followNativeRotation45=new Quaternion[followNative45.Length];followNativeScale45=new Vector3[followNative45.Length];followOwner45=cloth;
  File.WriteAllLines(Path.Combine(dir,"bones.txt"),followSources45.Select(t=>t.name).ToArray());FollowBindings45(dir);FollowSettings45(dir);VelocityContract43(dir);DampingContract45(dir);
  var root=cc.transform;var oldP=root.localPosition;var oldQ=root.localRotation;int previousCaptureRate=Time.captureFramerate;Time.captureFramerate=60;
  int oldWidth=Screen.width,oldHeight=Screen.height;bool oldFullScreen=Screen.fullScreen;Screen.SetResolution(640,360,false);
  File.WriteAllText(Path.Combine(dir,"simulation-clock.json"),"{\"capture_framerate\":60,\"fps_benchmark\":false,\"background_window\":[640,360],\"face_capture\":[600,700],\"reason\":\"Deterministic motion despite shared GPU load; offscreen captures retain resolution; performance measured separately\"}");
  string[] phases=owned==null?new[]{"held","rock","settle"}:new[]{"held","arms","walk","wide"};
  try{for(int phase=0;phase<phases.Length;phase++){
   string name=phases[phase];followRock45=false;root.localPosition=oldP;root.localRotation=oldQ;
   if(owned!=null){int[] pose=name=="arms"?new[]{0,4,14}:name=="walk"?new[]{0,3,0}:name=="wide"?new[]{4,143,1}:new[]{0,0,1};owned.LoadAnime(pose[0],pose[1],pose[2],0);cc.animBody.speed=1;}
   for(int f=0;f<60;f++)yield return null;
   float start=Time.time;int frames=owned==null?(name=="rock"?360:240):360;var rows=new List<string>{"frame,time,dt,blend,resets,animation_time,animation_speed,wall_dt"};
   float worstAngle=-1;int worstFrame=-1;FollowPose45 worstPose=null;
   followRestPosition45=oldP;followRestRotation45=oldQ;followStart45=start;followRock45=name=="rock";
   using(var stream=new MemoryStream())using(var w=new BinaryWriter(stream)){
    w.Write(followSources45.Length);w.Write(frames);
    for(int f=0;f<frames;f++){
     yield return new WaitForEndOfFrame();w.Write(Time.deltaTime);
     float angle=0;for(int i=0;i<headBones.Length;i++)angle=Mathf.Max(angle,Quaternion.Angle(headRest[i],headBones[i].localRotation));if(angle>worstAngle){worstAngle=angle;worstFrame=f;worstPose=new FollowPose45(all);}
     for(int i=0;i<followSources45.Length;i++){var raw=followRaw45[i];var shown=followDisplayed45[i]==followSources45[i]?followSources45[i].localRotation:Quaternion.Inverse(followSources45[i].parent.rotation)*followDisplayed45[i].rotation;foreach(var q in new[]{raw,shown}){w.Write(q.x);w.Write(q.y);w.Write(q.z);w.Write(q.w);}}
     int resets=cc.GetComponentsInChildren<DynamicBone>(true).Where(d=>d.GetComponent("PhysicsRadii35")!=null).Sum(d=>(int)Field(d.GetComponent("PhysicsRadii35"),"Resets"));rows.Add(f+","+F(Time.time)+","+F(Time.deltaTime)+","+F((float)Field(bridge,"SourcePhysicsBlend"))+","+resets+","+F(cc.animBody.GetCurrentAnimatorStateInfo(0).normalizedTime)+","+F(cc.animBody.speed)+","+F(Time.unscaledDeltaTime));
     if(f%120==0)File.WriteAllText(Path.Combine(dir,"progress.txt"),name+" "+f+"/"+frames);
    }File.WriteAllBytes(Path.Combine(dir,name+".bin"),stream.ToArray());
   }
   File.WriteAllLines(Path.Combine(dir,name+".csv"),rows.ToArray());CaptureView(dir,name+"-front",name=="wide"?35:0,name=="wide"?-65:0,false);CaptureView(dir,name+"-face",25,0,true);Geometry(dir,name);
   File.WriteAllText(Path.Combine(dir,name+"-bridge.json"),JsonUtility.ToJson(bridge));
   if(worstPose!=null){
    // Apply before the next skinning update. Replaying after Camera.Render
    // can mix cached skinning from the current frame with old transforms.
    followPlayback45=worstPose;followRestore45=null;
    try{yield return null;yield return new WaitForEndOfFrame();if(followRestore45==null)throw new Exception("Snapshot was not applied before skinning");CaptureView(dir,name+"-maximum-head",25,0,true);}
    finally{followPlayback45=null;if(followRestore45!=null)followRestore45.Apply();followRestore45=null;}
    File.WriteAllText(Path.Combine(dir,name+"-maximum-head.json"),"{\"frame\":"+worstFrame+",\"maximum_local_rotation_from_start\":"+F(worstAngle)+",\"rendered_before_skinning\":true}");
   }
  }}finally{followPlayback45=null;followRestore45=null;Screen.SetResolution(oldWidth,oldHeight,oldFullScreen);Time.captureFramerate=previousCaptureRate;followRock45=false;followOwner45=null;root.localPosition=oldP;root.localRotation=oldQ;shapeViews=false;}
  File.WriteAllText(Path.Combine(dir,"native-follow.json"),"{\"native_transforms\":"+followNative45.Length+",\"maximum_filter_write_error\":"+F(followNativeError45)+"}");if(followNativeError45>1e-5f)throw new Exception("Secondary filter changed native transforms");
 }
}
