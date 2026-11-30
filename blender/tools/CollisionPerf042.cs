using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using BepInEx;
using HarmonyLib;
using UnityEngine;

[BepInPlugin("local.pmx2kk.collisionperf042","PMX2KK temporary frame timing","1.0")]
[BepInProcess("CharaStudio.exe")]
[BepInProcess("Koikatu.exe")]
[BepInDependency("local.pmx2kk.sourceheadbridge")]
public sealed class CollisionPerf042 : BaseUnityPlugin {
    static string folder; static bool skipProjection,skipGuard; static readonly string Root=Environment.GetEnvironmentVariable("PMX2KK_AUDIT_ROOT") ?? Path.Combine(Paths.GameRootPath,"PMX2KK-Audit");
    static bool ProjectionGate(){return !skipProjection;} static bool GuardGate(){return !skipGuard;}
    static string model;
    static bool recording;
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;
    static readonly Dictionary<MethodBase,int> slots = new Dictionary<MethodBase,int>();
    static readonly List<string> names = new List<string>();
    static readonly long[] ticks = new long[32];
    static readonly int[] calls = new int[32];
    static readonly double tickMs = 1000.0 / Stopwatch.Frequency;
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentThread();
    [DllImport("kernel32.dll")] static extern bool GetThreadTimes(IntPtr handle,out long creation,out long exit,out long kernel,out long user);
    static double CpuMs() {long c,e,k,u; return GetThreadTimes(GetCurrentThread(),out c,out e,out k,out u)?(k+u)/10000.0:-1;}
    static string F(double value){return value.ToString("F3",CultureInfo.InvariantCulture);}
    static void Log(string value){File.AppendAllText(Path.Combine(folder,"events.txt"),DateTime.UtcNow.ToString("o")+" "+value+Environment.NewLine);}
    static readonly int[] nesting = new int[32];
    static void Enter(MethodBase __originalMethod,out long __state){int index=slots[__originalMethod];__state=++nesting[index]==1?Stopwatch.GetTimestamp():0;}
    static void Leave(MethodBase __originalMethod,long __state){
        int index=slots[__originalMethod];
        nesting[index]--;if(__state==0)return;
        long elapsed=Stopwatch.GetTimestamp()-__state;
        if(recording){ticks[index]+=elapsed;calls[index]++;}
        if(index<loadSlots) Log(model+" "+names[index]+" "+F(elapsed*tickMs)+" ms");
    }
    static int loadSlots;
    static void CleanupReason(PMX2KK.Integration35 __instance){
        var cc=__instance.GetComponent<ChaControl>();if(!__instance.Ready||cc==null)return;
        var ownerType=__instance.GetType();
        var face=cc.rendFace as SkinnedMeshRenderer;
        var body=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).FirstOrDefault(r=>r.name=="o_body_a");
        var observed=new UnityEngine.Object[]{face==null?null:face.sharedMesh,body==null?null:body.sharedMesh,cc.objClothes[0],cc.objHair[1]};
        var fields=new[]{"watchedFace","watchedBody","watchedClothes","watchedHair"};
        var changed=new List<string>();
        for(int i=0;i<fields.Length;i++)if((UnityEngine.Object)ownerType.GetField(fields[i],Flags).GetValue(__instance)!=observed[i])changed.Add(fields[i]);
        Log(model+" cleanup after ready; changed="+String.Join(",",changed.ToArray())+" caller="+new StackTrace(1,false).ToString());
    }
    void Hook(Harmony h,Type type,string name){
        var m=type.GetMethod(name,Flags);
        slots.Add(m,names.Count); names.Add(type.Name+"."+name);
        h.Patch(m,new HarmonyMethod(typeof(CollisionPerf042).GetMethod("Enter",Flags)),new HarmonyMethod(typeof(CollisionPerf042).GetMethod("Leave",Flags)));
    }
    void Awake(){
        var executable=Process.GetCurrentProcess().MainModule.FileName;
        var dir=Path.GetDirectoryName(executable);
        if(Path.GetFullPath(dir)!=Path.Combine(Root,"work/game041").Replace('/',Path.DirectorySeparatorChar))return;
        string label=File.ReadAllText(Path.Combine(Root,"work/collision042/run.txt")).Trim();
        if(label=="off")return;
        Screen.SetResolution(2560,1440,false);
        folder=Path.Combine(Root,"reports/collision042/"+label);Directory.CreateDirectory(folder);
        Application.targetFrameRate=60;QualitySettings.vSyncCount=0;
        Log("probe started");
        Application.runInBackground=true;
        StartCoroutine(Guard());
    }
    IEnumerator Guard(){
        bool maker=Process.GetCurrentProcess().ProcessName.Equals("Koikatu",StringComparison.OrdinalIgnoreCase);
        InstallTimers();
        var routine=maker?MakerLoads():Run();
        while(true){
            object item;
            try{if(!routine.MoveNext())break;item=routine.Current;}
            catch(Exception err){Log("FAILED "+err);break;}
            yield return item;
        }
        Log("FINISHED"); File.WriteAllText(Path.Combine(folder,"complete.txt"),"done");Application.Quit();
    }
    void InstallTimers(){
        var asm=typeof(PMX2KK.Integration35).Assembly;
        var h=new Harmony("local.pmx2kk.collisionperf042");
        h.Patch(typeof(PMX2KK.Integration35).GetMethod("Cleanup",Flags),new HarmonyMethod(typeof(CollisionPerf042).GetMethod("CleanupReason",Flags)));
        foreach(string n in new[]{"SetupNow","ApplyBody","AlignHair36","ApplyPhysics"})Hook(h,typeof(PMX2KK.Integration35),n);
        foreach(string n in new[]{"Apply","Median","Raster"})Hook(h,asm.GetType("PMX2KK.SeamColor35"),n);
        loadSlots=names.Count;
        Hook(h,asm.GetType("PMX2KK.NativeMotion39"),"ApplyScales");
        Hook(h,asm.GetType("PMX2KK.CollarMorph35"),"Update");
        Hook(h,asm.GetType("PMX2KK.PhysicsContact35"),"BeforeApply");
        Hook(h,typeof(DynamicBone),"LateUpdate");
        Hook(h,asm.GetType("PMX2KK.ClothCoupling41"),"Update");
        h.Patch(asm.GetType("PMX2KK.PhysicsContact35").GetMethod("BeforeApply",Flags),new HarmonyMethod(typeof(CollisionPerf042).GetMethod("ProjectionGate",Flags)){priority=Priority.First});
        h.Patch(asm.GetType("PMX2KK.ClothCoupling41").GetMethod("Update",Flags),new HarmonyMethod(typeof(CollisionPerf042).GetMethod("GuardGate",Flags)){priority=Priority.First});
    }
    IEnumerator MakerLoads(){
        var title=FindObjectOfType<TitleScene>();
        while(title==null||!title.enabled){yield return null;title=FindObjectOfType<TitleScene>();}
        yield return new WaitForSecondsRealtime(4);title.OnCustomFemale();
        double enter=Time.realtimeSinceStartup;
        while(!KKAPI.Maker.MakerAPI.InsideAndLoaded){
            if(Time.realtimeSinceStartup-enter>120)throw new Exception("Maker startup timeout");
            yield return null;
        }
        var cc=KKAPI.Maker.MakerAPI.GetCharacterControl();
        foreach(string line in File.ReadAllLines(Path.Combine(Root,"work/collision042/cards.txt"))){
            var spec=line.Split('|');model="maker-"+spec[0];
            long start=Stopwatch.GetTimestamp(),last=start;double worst=0;
            cc.chaFile.LoadFileLimited(spec[1],cc.sex,true,true,true,true,true);
            cc.ChangeCoordinateType(true);cc.Reload(false,false,false,false);
            Singleton<ChaCustom.CustomBase>.Instance.updateCustomUI=true;
            Log(model+" load request returned in "+F((Stopwatch.GetTimestamp()-start)*tickMs));
            PMX2KK.Integration35 bridge;
            do{
                yield return null;long now=Stopwatch.GetTimestamp();worst=Math.Max(worst,(now-last)*tickMs);last=now;
                bridge=cc.GetComponent<PMX2KK.Integration35>();
                if(bridge!=null&&bridge.Failed)throw new Exception(bridge.Status);
                if((now-start)*tickMs>100000)throw new Exception("Maker reload timed out");
            }while(!cc.loadEnd||(spec[0]!="native"&&(bridge==null||!bridge.Ready)));
            Log(model+" readyWall="+F((Stopwatch.GetTimestamp()-start)*tickMs)+" worstLoadFrame="+F(worst));
            yield return new WaitForSecondsRealtime(12);
        }
    }
    IEnumerator Run(){
        Studio.Studio studio;long mark=0;
        do{
            yield return null;studio=FindObjectOfType<Studio.Studio>();
            if((Stopwatch.GetTimestamp()-mark)*tickMs>8000){mark=Stopwatch.GetTimestamp();Log("waiting for studio: scene="+UnityEngine.SceneManagement.SceneManager.GetActiveScene().name+" studio="+(studio!=null)+" camera="+(studio!=null&&studio.cameraCtrl!=null));}
        }while(studio==null||studio.cameraCtrl==null||!Singleton<Studio.Info>.Instance.isLoadList);
        if(studio.dicObjectCtrl.Count!=0)throw new Exception("Test requires fresh empty studio");
        Log("machine "+SystemInfo.processorType+" logical="+SystemInfo.processorCount+" gpu="+SystemInfo.graphicsDeviceName+" "+Screen.width+"x"+Screen.height+" refresh="+Screen.currentResolution.refreshRate+" target="+Application.targetFrameRate+" vsync="+QualitySettings.vSyncCount);
        foreach(string line in File.ReadAllLines(Path.Combine(Root,"work/collision042/cards.txt"))){
            var spec=line.Split('|');model=spec[0];
            long start=Stopwatch.GetTimestamp(),previous=start;double worst=0;
            var obj=Studio.AddObjectFemale.Add(spec[1]);Log(model+" AddObjectFemale.Add "+F((Stopwatch.GetTimestamp()-start)*tickMs)+" ms");
            var cc=obj.charInfo;PMX2KK.Integration35 bridge;
            do{
                yield return null;long now=Stopwatch.GetTimestamp();worst=Math.Max(worst,(now-previous)*tickMs);previous=now;
                bridge=cc.GetComponent<PMX2KK.Integration35>();
                if(bridge!=null&&bridge.Failed)throw new Exception(bridge.Status);
                if((now-start)*tickMs>180000)throw new Exception("load timeout");
            }while(!cc.loadEnd||(model!="native"&&(bridge==null||!bridge.Ready)));
            Log(model+" readyWall="+F((Stopwatch.GetTimestamp()-start)*tickMs)+" worstLoadFrame="+F(worst));
            obj.LoadAnime(0,3,0,0);
            var chains=cc.GetComponentsInChildren<PMX2KK.PhysicsRadii35>(true);
            var dyn=chains.Select(x=>x.GetComponent<DynamicBone>()).ToArray();
            var outfits=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(x=>x.sharedMesh!=null&&x.sharedMesh.name.StartsWith("PMX2KK_outfit")).ToArray();
            yield return new WaitForSecondsRealtime(1);
            var originalParticles=chains.Select(x=>x.Particles).ToArray();
            var enabled=dyn.Select(x=>x.enabled).ToArray();
            var visible=outfits.Select(x=>x.enabled).ToArray();
            Log(model+" chains="+chains.Length+" particles="+originalParticles.Sum(a=>a==null?0:a.Length)+" colliderPairsPerSweep="+dyn.Select((d,i)=>d.m_Colliders.Count*Math.Max(0,originalParticles[i]==null?0:originalParticles[i].Length-1)).Sum());
            var phases=model=="native"?new[]{"full","vmdFull"}:new[]{"full","noProjection","noGuard","noExtra","restored","vmdFull","vmdNoExtra","vmdRestored"};
            if(!File.ReadAllText(Path.Combine(Root,"work/collision042/run.txt")).Contains("baseline"))phases=new[]{"full","restored","vmdFull","vmdRestored"};
            object vmd=null;Type vmdType=null;
            foreach(var phase in phases){
                if(phase=="vmdFull"){
                    var plugin=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("KKVMDPlayPlugin.VMDAnimationController")).FirstOrDefault(t=>t!=null);
                    if(plugin==null){Log("VMD plugin absent");continue;}
                    vmd=plugin.GetMethod("Install",Flags).Invoke(null,new object[]{cc});vmdType=vmd.GetType();
                    vmdType.GetMethod("LoadVMDAnimation",new[]{typeof(string)}).Invoke(vmd,new object[]{Path.Combine(Root,"../pmx2kk-perf-0310/arm-turn.vmd")});
                    yield return new WaitForSecondsRealtime(2);
                    vmdType.GetProperty("VMDAnimEnabled").SetValue(vmd,true,null);
                    vmdType.GetProperty("Loop").SetValue(vmd,true,null);
                    vmdType.GetMethod("Play").Invoke(vmd,null);
                }
                if(phase=="vmdNativeBody"){
                    cc.ChangeClothes(0,0,0,0,0,true);
                    yield return new WaitForSecondsRealtime(2);
                    while(!bridge.Ready&&!bridge.Failed)yield return null;
                    if(bridge.Failed)throw new Exception(bridge.Status);
                    dyn=cc.GetComponentsInChildren<PMX2KK.PhysicsRadii35>(true).Select(x=>x.GetComponent<DynamicBone>()).ToArray();
                    outfits=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(x=>x.sharedMesh!=null&&x.sharedMesh.name.StartsWith("PMX2KK_outfit")).ToArray();
                    Log("replacement outfitRenderers="+outfits.Length+" topID="+cc.nowCoordinate.clothes.parts[0].id+" body="+bridge.Body.sharedMesh.name+" face="+bridge.Face.sharedMesh.name+" chains="+bridge.DynamicChains);
                }else{
                 cc.SetClothesState(0,(byte)(phase=="dressOff"?2:0),true);
                 for(int i=0;i<chains.Length;i++){
                    skipProjection=phase=="noProjection"||phase=="noExtra"||phase=="vmdNoExtra";skipGuard=phase=="noGuard"||phase=="noExtra"||phase=="vmdNoExtra";
                    dyn[i].enabled=phase!="noGeneratedChains"&&enabled[i];
                }
                 for(int i=0;i<outfits.Length;i++)outfits[i].enabled=phase!="meshHidden"&&visible[i];
                }
                yield return new WaitForSecondsRealtime(1);
                var rendererState=String.Join(" ",outfits.Select(x=>x.name+":"+x.enabled+"/"+x.gameObject.activeInHierarchy+"/"+x.isVisible).ToArray());
                Log(model+" "+phase+" outfits enabled/active/visible="+rendererState+" solverActive="+dyn.Count(x=>x.isActiveAndEnabled)+" target="+Application.targetFrameRate+" vsync="+QualitySettings.vSyncCount+" screen="+Screen.width+"x"+Screen.height);
                if(vmd!=null)Log("VMD time before "+vmdType.GetMethod("GetAnimTime").Invoke(vmd,null));
                var rows=new List<string>();
                var spans=new List<double>(); var budgets=new List<long[]>(); var counts=new List<int[]>();
                var wallStart=Stopwatch.GetTimestamp();long last=wallStart;int g0=GC.CollectionCount(0);double cpuStart=CpuMs();
                do{
                    Array.Clear(ticks,0,ticks.Length);Array.Clear(calls,0,calls.Length);recording=true;
                    yield return null;
                    recording=false;long now=Stopwatch.GetTimestamp();spans.Add((now-last)*tickMs);last=now;
                    budgets.Add((long[])ticks.Clone());counts.Add((int[])calls.Clone());
                }while(spans.Count<1000&&((last-wallStart)*tickMs<6000||spans.Count<30));
                Log(model+" "+phase+" n="+spans.Count+" mainCPU/frame="+F((CpuMs()-cpuStart)/spans.Count)+" gc0="+(GC.CollectionCount(0)-g0));
                if(vmd!=null)Log("VMD time after "+vmdType.GetMethod("GetAnimTime").Invoke(vmd,null));
                rows.Add("wall_ms,"+String.Join(",",names.Select(n=>n+"_ms,"+n+"_calls").ToArray()));
                for(int i=0;i<spans.Count;i++)rows.Add(F(spans[i])+","+String.Join(",",names.Select((n,j)=>F(budgets[i][j]*tickMs)+","+counts[i][j]).ToArray()));
                File.WriteAllLines(Path.Combine(folder,model+"-"+phase+".csv"),rows.ToArray());
            }
            Studio.Studio.DeleteNode(obj.treeNodeObject);yield return new WaitForSecondsRealtime(1);
        }
    }
}
