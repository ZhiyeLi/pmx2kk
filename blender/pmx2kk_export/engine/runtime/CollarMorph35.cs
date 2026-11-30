using System;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;
namespace PMX2KK {
 public sealed class CollarMorph35 {
  class Morph {public int index;public float frameWeight,prior=Single.NaN;public Vector3[] delta;}
  readonly Integration35 owner;readonly Vector3[] basis;int[] destinations;readonly List<Morph> morphs=new List<Morph>();
  static Matrix4x4 Blend(Matrix4x4[] matrices,BoneWeight w){var result=new Matrix4x4();var ids=new[]{w.boneIndex0,w.boneIndex1,w.boneIndex2,w.boneIndex3};var weights=new[]{w.weight0,w.weight1,w.weight2,w.weight3};for(int i=0;i<4;i++)for(int j=0;j<16;j++)result[j]+=matrices[ids[i]][j]*weights[i];return result;}
  static Matrix4x4[] Skin(SkinnedMeshRenderer r){return r.bones.Select((bone,i)=>bone.localToWorldMatrix*r.sharedMesh.bindposes[i]).ToArray();}
  public CollarMorph35(Integration35 value){
   owner=value;var body=owner.Body.sharedMesh;var face=owner.Face.sharedMesh;basis=body.vertices;var fv=face.vertices;var ids=face.GetTriangles(1).Distinct().ToArray();var bs=Skin(owner.Body);var fs=Skin(owner.Face);var bw=body.boneWeights;var fw=face.boneWeights;var source=ids.Select(i=>Blend(fs,fw[i]).MultiplyPoint3x4(fv[i])).ToArray();var bindings=owner.Config.body.morph_anchors;int count=bindings==null?owner.Config.body.added.Length:bindings.Length,offset=owner.Config.body.vertex_count;var indices=new int[count];var maps=new Matrix4x4[count];destinations=new int[count];
   for(int i=0;i<count;i++){var binding=bindings==null?null:bindings[i];int destination=binding==null?offset+i:binding.index;destinations[i]=destination;var b=Blend(bs,bw[destination]);var point=b.MultiplyPoint3x4(basis[destination]);float factor=1;
    if(binding!=null){var sourceMatrix=new Matrix4x4();for(int k=0;k<binding.bones.Length;k++)for(int j=0;j<16;j++)sourceMatrix[j]+=bs[binding.bones[k]][j]*binding.weights[k];point=sourceMatrix.MultiplyPoint3x4(Integration35.V(binding.position));factor=binding.weight;}
    float best=Single.MaxValue;int index=-1;for(int j=0;j<source.Length;j++){float distance=(source[j]-point).sqrMagnitude;if(distance<best){best=distance;index=ids[j];}}if(best>2.5e-9f)throw new Exception("Authored face boundary did not match local patch: "+Mathf.Sqrt(best));indices[i]=index;maps[i]=b.inverse*Blend(fs,fw[index]);for(int j=0;j<16;j++)maps[i][j]*=factor;}
   var delta=new Vector3[fv.Length];var normals=new Vector3[fv.Length];var tangents=new Vector3[fv.Length];
   for(int shape=0;shape<face.blendShapeCount;shape++){int frame=face.GetBlendShapeFrameCount(shape)-1;face.GetBlendShapeFrameVertices(shape,frame,delta,normals,tangents);var row=Enumerable.Range(0,count).Select(i=>maps[i].MultiplyVector(delta[indices[i]])).ToArray();if(row.Any(v=>v.sqrMagnitude>1e-14f))morphs.Add(new Morph{index=shape,frameWeight=face.GetBlendShapeFrameWeight(shape,frame),delta=row});}
   owner.CollarMorphs=morphs.Count;
  }
  public void Update(){
   if(morphs.Count==0)return;bool changed=false;foreach(var morph in morphs){float weight=owner.Face.GetBlendShapeWeight(morph.index)/morph.frameWeight;if(Single.IsNaN(morph.prior)||Mathf.Abs(weight-morph.prior)>1e-6f){morph.prior=weight;changed=true;}}if(!changed)return;var points=(Vector3[])basis.Clone();int start=owner.Config.body.vertex_count;foreach(var morph in morphs)if(Mathf.Abs(morph.prior)>1e-8f)for(int i=0;i<morph.delta.Length;i++)points[destinations[i]]+=morph.delta[i]*morph.prior;owner.Body.sharedMesh.vertices=points;
  }
 }
}
