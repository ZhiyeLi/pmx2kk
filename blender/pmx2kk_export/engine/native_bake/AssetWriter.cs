using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using UnityPlugin;
using SlimDX;
public static class NativeAssetWriter51 {
 static Vector3 V(BinaryReader r){return new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());}
 static Matrix M(BinaryReader r){var m=new Matrix();for(int i=0;i<4;i++)for(int j=0;j<4;j++)m[j,i]=r.ReadSingle();return m;}
 public static void Write(SkinnedMeshRenderer renderer,Transform[] bones,string file,string name){
  var m=renderer.m_Mesh.instance;var oldChannels=m.m_Shapes.channels.ToArray();
  using(var r=new BinaryReader(File.OpenRead(file))){
   if(r.ReadInt32()!=0x35324D50)throw new InvalidDataException("Bad mesh payload");int n=r.ReadInt32(),parts=r.ReadInt32(),nb=r.ReadInt32(),shapes=r.ReadInt32();if(bones.Length!=nb||bones.Any(b=>b==null))throw new InvalidDataException("Invalid bone table");
   var pos=new Vector3[n];var normal=new Vector3[n];var uv=new Vector2[n];m.m_Skin.Clear();
   for(int i=0;i<n;i++){pos[i]=V(r);normal[i]=V(r);uv[i]=new Vector2(r.ReadSingle(),r.ReadSingle());var b=new BoneInfluence();b.boneIndex=new int[4];b.weight=new float[4];for(int j=0;j<4;j++)b.boneIndex[j]=r.ReadInt32();for(int j=0;j<4;j++)b.weight[j]=r.ReadSingle();m.m_Skin.Add(b);}
   m.m_BindPose.Clear();for(int i=0;i<nb;i++)m.m_BindPose.Add(M(r));
   m.m_BoneNameHashes.Clear();foreach(var b in bones)m.m_BoneNameHashes.Add(Animator.StringToHash(b.m_GameObject.instance.m_Name));
   if(name.StartsWith("PM51_face")||name.StartsWith("PM51_hair")||name.StartsWith("PM51_outfit")){
    if(m.m_VertexData.m_VertexCount!=n)throw new InvalidDataException("Source vertex order changed");
    using(var w=new BinaryWriter(new MemoryStream(m.m_VertexData.m_DataSize))){
     for(int channel=0;channel<2;channel++){var c=m.m_VertexData.m_Channels[channel];var stream=m.m_VertexData.m_Streams[c.stream];if(c.format!=0||c.dimension<3)throw new InvalidDataException("Unsupported source vertex channel");for(int i=0;i<n;i++){w.BaseStream.Position=stream.offset+i*stream.stride+c.offset;var v=channel==0?pos[i]:normal[i];w.Write(v.X);w.Write(v.Y);w.Write(v.Z);}}
    }
    renderer.m_Bones.Clear();foreach(var b in bones)renderer.m_Bones.Add(new PPtr<Transform>(b));m.m_Name=name;return;
   }
   // Explicit float channels avoid FBX vertex reordering and morph axis conversion.
   var vd=m.m_VertexData;vd.m_VertexCount=(uint)n;vd.m_Channels.Clear();
   for(int i=0;i<8;i++)vd.m_Channels.Add(new ChannelInfo(0,0,0,0));
   vd.m_Channels[0]=new ChannelInfo(0,0,0,3);vd.m_Channels[1]=new ChannelInfo(0,12,0,3);vd.m_Channels[3]=new ChannelInfo(0,24,0,2);vd.m_Channels[7]=new ChannelInfo(0,32,0,4);
   vd.m_Streams.Clear();vd.m_Streams.Add(new StreamInfo(139,0,48,0,0));vd.m_CurrentChannels=139;vd.m_DataSize=new byte[n*48];
   using(var w=new BinaryWriter(new MemoryStream(vd.m_DataSize)))for(int i=0;i<n;i++){w.Write(pos[i].X);w.Write(pos[i].Y);w.Write(pos[i].Z);w.Write(normal[i].X);w.Write(normal[i].Y);w.Write(normal[i].Z);w.Write(uv[i].X);w.Write(uv[i].Y);w.Write(1f);w.Write(0f);w.Write(0f);w.Write(-1f);}
   var indices=new List<ushort>();m.m_SubMeshes.Clear();
   for(int part=0;part<parts;part++){int count=r.ReadInt32();var tri=new int[count];for(int i=0;i<count;i++){tri[i]=r.ReadInt32();if(tri[i]<0||tri[i]>=n||tri[i]>65535)throw new InvalidDataException("Invalid triangle");}int lo=count==0?0:tri.Min(),hi=count==0?-1:tri.Max();var sub=new SubMesh();sub.firstByte=(uint)(indices.Count*2);sub.indexCount=(uint)count;sub.firstVertex=(uint)lo;sub.vertexCount=(uint)(hi-lo+1);sub.topology=0;sub.localAABB=new AABB();sub.localAABB.m_Center=Vector3.Zero;sub.localAABB.m_Extent=new Vector3(3,3,3);m.m_SubMeshes.Add(sub);indices.AddRange(tri.Select(x=>(ushort)x));}
   m.m_IndexBuffer=new byte[indices.Count*2];Buffer.BlockCopy(indices.ToArray(),0,m.m_IndexBuffer,0,m.m_IndexBuffer.Length);
   m.m_Shapes.vertices.Clear();m.m_Shapes.shapes.Clear();m.m_Shapes.channels.Clear();m.m_Shapes.fullWeights.Clear();renderer.m_BlendShapeWeights.Clear();
   for(int s=0;s<shapes;s++){string channel=r.ReadString();float weight=r.ReadSingle();var old=oldChannels.FirstOrDefault(c=>c.name==channel);if(old==null)throw new InvalidDataException("Missing expression interface "+channel);uint start=(uint)m.m_Shapes.vertices.Count;for(int i=0;i<n;i++){var d=V(r);if(d.LengthSquared()>1e-18f)m.m_Shapes.vertices.Add(new BlendShapeVertex{index=(uint)i,vertex=d,normal=Vector3.Zero,tangent=Vector3.Zero});}m.m_Shapes.shapes.Add(new MeshBlendShape{firstVertex=start,vertexCount=(uint)m.m_Shapes.vertices.Count-start,hasNormals=false,hasTangents=false});m.m_Shapes.channels.Add(new MeshBlendShapeChannel{name=channel,nameHash=old.nameHash,frameIndex=s,frameCount=1});m.m_Shapes.fullWeights.Add(weight);renderer.m_BlendShapeWeights.Add(0);}
   if(r.BaseStream.Position!=r.BaseStream.Length)throw new InvalidDataException("Unexpected mesh tail");
   renderer.m_Bones.Clear();foreach(var b in bones)renderer.m_Bones.Add(new PPtr<Transform>(b));m.m_Name=name;m.m_LocalAABB.m_Center=Vector3.Zero;m.m_LocalAABB.m_Extent=new Vector3(3,3,3);renderer.m_AABB.m_Center=Vector3.Zero;renderer.m_AABB.m_Extent=new Vector3(3,3,3);
   while(renderer.m_Materials.Count<parts)renderer.m_Materials.Add(renderer.m_Materials[0]);
  }
 }
}
