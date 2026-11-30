using System;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
namespace PMX2KK {
 // The visible body is rebased into a fitted rest surface. KK's invisible
 // interaction meshes must receive the SAME deformation and new inverse binds.
 public sealed class ContactSkin41:IDisposable {
  readonly Integration35 owner;readonly Vector3[] original,fitted;readonly Matrix4x4[] skin;readonly Dictionary<string,Matrix4x4> neutral;
  readonly Dictionary<string,Matrix4x4> templateBinds;
  readonly Dictionary<SkinnedMeshRenderer,Mesh> saved=new Dictionary<SkinnedMeshRenderer,Mesh>();
  readonly Dictionary<SkinnedMeshRenderer,Mesh> generated=new Dictionary<SkinnedMeshRenderer,Mesh>();
  static readonly BindingFlags BF=BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public;
  public int Count {get{return saved.Count;}}
  public ContactSkin41(Integration35 value,Mesh template){owner=value;original=template.vertices;fitted=Enumerable.Range(0,original.Length).Select(i=>new Vector3(value.Config.body.rest_vertices[3*i],value.Config.body.rest_vertices[3*i+1],value.Config.body.rest_vertices[3*i+2])).ToArray();neutral=value.Config.neutral.ToDictionary(x=>x.name,x=>Integration35.M(x.values));var matrices=value.Config.body.rest_skin.Select(x=>Integration35.M(x.values)).ToArray();skin=template.boneWeights.Select(w=>Blend(matrices,w)).ToArray();templateBinds=value.Body.bones.Select((b,i)=>new{name=b.name,bind=template.bindposes[i]}).ToDictionary(x=>x.name,x=>x.bind);}
  static Matrix4x4 Blend(Matrix4x4[] m,BoneWeight b){var ids=new[]{b.boneIndex0,b.boneIndex1,b.boneIndex2,b.boneIndex3};var weights=new[]{b.weight0,b.weight1,b.weight2,b.weight3};var q=new Matrix4x4();for(int i=0;i<4;i++)for(int j=0;j<16;j++)q[j]+=m[ids[i]][j]*weights[i];return q;}
  public void Apply(SkinnedCollisionHelper helper){
   var r=helper.GetComponent<SkinnedMeshRenderer>();if(r==null||r.sharedMesh==null||saved.ContainsKey(r)||!r.name.StartsWith("o_hit_")||r.bones.Any(b=>b==null||!neutral.ContainsKey(b.name)))return;
   // Only body contact meshes. Face contact meshes have a separate interface.
   var cc=owner.GetComponent<ChaControl>();if(cc.objHitBody==null||!r.transform.IsChildOf(cc.objHitBody.transform))return;
   var src=r.sharedMesh;int common=Array.FindIndex(r.bones,b=>templateBinds.ContainsKey(b.name));if(common<0)throw new InvalidOperationException("Contact mesh has no calibrated body bind: "+r.name);
   // Body and contact renderers use different authored origins. Recover their
   // relative rest frame from shared bone binds, never from the current pose.
   var frame=templateBinds[r.bones[common].name].inverse*src.bindposes[common];
   var mesh=UnityEngine.Object.Instantiate(src);mesh.name=src.name+" PMX2KK contact41";var v=src.vertices.Select(p=>frame.MultiplyPoint3x4(p)).ToArray();var normal=src.normals;var transfer=new Matrix4x4[v.Length];
   for(int i=0;i<v.Length;i++){
    // A small inverse-distance neighbourhood avoids Voronoi jumps at seams.
    int[] nearest={-1,-1,-1,-1};float[] distances={Single.MaxValue,Single.MaxValue,Single.MaxValue,Single.MaxValue};
    for(int j=0;j<original.Length;j++){float d=(v[i]-original[j]).sqrMagnitude;if(d>=distances[3])continue;int k=3;while(k>0&&d<distances[k-1]){distances[k]=distances[k-1];nearest[k]=nearest[k-1];k--;}distances[k]=d;nearest[k]=j;}
    Vector3 p=Vector3.zero;var linear=new Matrix4x4();float total=0;for(int k=0;k<4;k++){if(nearest[k]<0)continue;int j=nearest[k];float w=1/Mathf.Max(distances[k],1e-10f);total+=w;p+=(fitted[j]+skin[j].MultiplyVector(v[i]-original[j]))*w;for(int a=0;a<16;a++)linear[a]+=skin[j][a]*w;}
    v[i]=p/total;for(int a=0;a<16;a++)linear[a]/=total;transfer[i]=linear*frame;if(normal.Length==v.Length)normal[i]=transfer[i].inverse.transpose.MultiplyVector(normal[i]).normalized;
   }
   mesh.vertices=v;if(normal.Length==v.Length)mesh.normals=normal;mesh.bindposes=r.bones.Select(b=>neutral[b.name].inverse).ToArray();
   // Preserve the native contact blendshape interface, in the fitted metric.
   mesh.ClearBlendShapes();for(int shape=0;shape<src.blendShapeCount;shape++)for(int f=0;f<src.GetBlendShapeFrameCount(shape);f++){var dv=new Vector3[v.Length];var dn=new Vector3[v.Length];var dt=new Vector3[v.Length];src.GetBlendShapeFrameVertices(shape,f,dv,dn,dt);for(int i=0;i<dv.Length;i++){dv[i]=transfer[i].MultiplyVector(dv[i]);dn[i]=transfer[i].inverse.transpose.MultiplyVector(dn[i]);dt[i]=transfer[i].MultiplyVector(dt[i]);}mesh.AddBlendShapeFrame(src.GetBlendShapeName(shape),src.GetBlendShapeFrameWeight(shape,f),dv,dn,dt);}mesh.RecalculateBounds();
   saved[r]=src;generated[r]=mesh;bool initialized=(bool)typeof(SkinnedCollisionHelper).GetField("IsInit",BF).GetValue(helper);if(initialized){helper.Release();typeof(SkinnedCollisionHelper).GetField("IsInit",BF).SetValue(helper,false);}r.sharedMesh=mesh;if(initialized)helper.Init();owner.ContactMeshes=Count;
  }
  public static void BeforeInit(SkinnedCollisionHelper __instance){var cc=__instance.GetComponentInParent<ChaControl>();var owner=cc==null?null:cc.GetComponent<Integration35>();if(owner!=null&&owner.Contacts!=null)owner.Contacts.Apply(__instance);}
  public void Refresh(){foreach(var r in saved.Keys.Where(r=>r==null).ToArray()){UnityEngine.Object.Destroy(generated[r]);generated.Remove(r);saved.Remove(r);}owner.ContactMeshes=Count;}
  public void Dispose(){foreach(var p in saved){var changed=generated[p.Key];if(p.Key!=null&&p.Key.sharedMesh==changed){p.Key.sharedMesh=p.Value;var h=p.Key.GetComponent<SkinnedCollisionHelper>();if(h!=null){h.Release();typeof(SkinnedCollisionHelper).GetField("IsInit",BF).SetValue(h,false);h.Init();}}UnityEngine.Object.Destroy(changed);}saved.Clear();generated.Clear();}
 }
}
