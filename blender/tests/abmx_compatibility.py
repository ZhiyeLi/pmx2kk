"""Compile the real reflection adapter against independent managed fixtures.

No KK installation, game process, or runtime patches are used by these tests.
"""
import os
import subprocess
import uuid
from pathlib import Path

adapter = Path(__file__).resolve().parents[1] / 'pmx2kk_export/engine/runtime/AbmxCompatibility50.cs'
csc = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
unity = '''namespace UnityEngine {
 public class Component {} public class Transform {}
 public struct Vector3 {public float x,y,z;public Vector3(float a,float b,float c){x=a;y=b;z=c;}public static Vector3 one {get{return new Vector3(1,1,1);}}}
}'''
abmx = '''namespace KKABMX.Core {
 public enum BoneLocation {Unknown=-1,BodyTop=0,Accessory=1}
 public enum Outfit {First=0,Second=1}
 public class BoneModifierData {public UnityEngine.Vector3 ScaleModifier=new UnityEngine.Vector3(2,3,4);}
 public class BoneModifier {
  public string BoneName {get;set;} public BoneLocation BoneLocation {get;set;}
  public UnityEngine.Transform BoneTransform {get;set;}
  public void Apply(Outfit o){}
  public BoneModifierData GetModifier(Outfit o){if(o!=Outfit.Second)throw new System.Exception("coordinate conversion failed");return new BoneModifierData();}
 }
 public class BoneController:UnityEngine.Component {
  public System.Collections.Generic.IEnumerable<BoneModifier> GetAllModifiers(){
   yield return new BoneModifier{BoneName="head",BoneLocation=BoneLocation.BodyTop};
   yield return new BoneModifier{BoneName="accessory",BoneLocation=BoneLocation.Accessory};
  }
  public System.Collections.Generic.IEnumerable<BoneModifier> GetAllModifiers(BoneLocation b){throw new System.Exception("wrong overload");}
  private void LateUpdate(){} private static void HandleDynamicBoneModifiers(BoneModifier m){}
 }
}'''
success = '''class Test {static int Main(){
 PMX2KK.AbmxCompatibility50.Initialize();
 var values=PMX2KK.AbmxCompatibility50.Scales(new KKABMX.Core.BoneController(),1);
 if(values.Count!=1||values["head"].y!=3)return 1;
 var transform=new UnityEngine.Transform();
 if(PMX2KK.AbmxCompatibility50.Bone(new KKABMX.Core.BoneModifier{BoneTransform=transform})!=transform)return 2;
 try{PMX2KK.AbmxCompatibility50.Scales(null,1);return 3;}catch(System.InvalidOperationException){}
 return 0;}}'''
failure = '''class Test {static int Main(){try{PMX2KK.AbmxCompatibility50.Initialize();return 1;}catch(System.Exception){return PMX2KK.AbmxCompatibility50.Controller==null?0:2;}}}'''
cases = {
    'KKABMX-compatible': unity+abmx+success,
    'KKSABMX-compatible': unity+abmx+success,
    'missing-ABMX': unity+failure,
    'missing-interface': unity+abmx.replace('private static void HandleDynamicBoneModifiers', 'private static void Renamed')+failure,
    'wrong-interface-type': unity+abmx.replace('public UnityEngine.Transform BoneTransform', 'public string BoneTransform')+failure,
}
root = Path(__file__).resolve().parents[1] / 'work/abmx-compatibility' / uuid.uuid4().hex
root.mkdir(parents=True)
for name, code in cases.items():
    source = root/(name+'.cs'); source.write_text(code, encoding='utf8')
    exe = root/(name+'.exe')
    subprocess.run([str(csc), '/nologo', '/target:exe', '/out:'+str(exe), str(adapter), str(source)], check=True)
    subprocess.run([str(exe)], check=True, timeout=15)
    print('PASS', name)
