"""Unity 2019 mesh serialization, including embedded skin indices and weights."""
import json,zlib
from pathlib import Path
import numpy as np
from . import mesh_payload as mp


def geometry(mt, rt, m, names):
    v=m['vertices'];n=len(v)
    if n>=65536:raise ValueError('Mesh exceeds 16-bit index budget')
    mt['m_BindPose']=[{f'e{r}{c}':float(a[r,c]) for r in range(4) for c in range(4)} for a in m['binds']]
    mt['m_BoneNameHashes']=[zlib.crc32(x.encode()) for x in names]
    # Float positions/normals/tangents/UV, four weights and four UInt32 indices.
    dtype=np.dtype([('pos','<f4',3),('normal','<f4',3),('tangent','<f4',4),('uv','<f4',2),('weights','<f4',4),('ids','<u4',4)])
    data=np.zeros(n,dtype=dtype);data['pos']=v['v'][:,:3];data['normal']=v['v'][:,3:6];data['uv']=v['v'][:,6:8]
    data['tangent'][:,0]=1;data['tangent'][:,3]=-1;data['weights']=v['weights'];data['ids']=v['ids']
    channels=[dict(stream=0,offset=0,format=0,dimension=0) for _ in range(14)]
    for i,offset,fmt,dim in ((0,0,0,3),(1,12,0,3),(2,24,0,4),(4,40,0,2),(12,48,0,4),(13,64,10,4)):
        channels[i].update(offset=offset,format=fmt,dimension=dim)
    mt['m_VertexData']=dict(m_VertexCount=n,m_Channels=channels,m_DataSize=data.tobytes())
    mt['m_StreamData']=dict(offset=0,size=0,path='');mt['m_IndexFormat']=0;mt['m_MeshCompression']=0
    mt['m_VariableBoneCountWeights']=dict(m_Data=[]);mt['m_BonesAABB']=[]
    xyz=lambda a:dict(zip(('x','y','z'),map(float,a)))
    lo=data['pos'].min(0);hi=data['pos'].max(0);bounds=dict(m_Center=xyz((lo+hi)/2),m_Extent=xyz((hi-lo)/2))
    mt['m_LocalAABB']=bounds;rt['m_AABB']=bounds
    subs=[];buf=[];offset=0
    for tri in m['triangles']:
        if len(tri) and (tri.min()<0 or tri.max()>=n):raise ValueError('Invalid mesh indices')
        low=int(tri.min()) if len(tri) else 0;high=int(tri.max()) if len(tri) else -1
        subs.append(dict(firstByte=offset,indexCount=len(tri),topology=0,baseVertex=0,firstVertex=low,vertexCount=high-low+1,localAABB=bounds))
        buf.append(np.asarray(tri,dtype='<u2').tobytes());offset+=len(tri)*2
    mt['m_SubMeshes']=subs;mt['m_IndexBuffer']=b''.join(buf)
    original={x['name']:x for x in mt['m_Shapes']['channels']};verts=[];shapes=[];chs=[];ws=[]
    for i,(name,weight,delta) in enumerate(m['shapes']):
        channel=dict(original.get(name,dict(name=name,nameHash=zlib.crc32(name.encode()))));channel.update(frameIndex=i,frameCount=1);chs.append(channel);ws.append(float(weight));start=len(verts)
        for vi in np.flatnonzero(np.sum(delta*delta,axis=1)>1e-18):verts.append(dict(index=int(vi),vertex=xyz(delta[vi]),normal=xyz([0,0,0]),tangent=xyz([0,0,0])))
        shapes.append(dict(firstVertex=start,vertexCount=len(verts)-start,hasNormals=False,hasTangents=False))
    mt['m_Shapes'].update(vertices=verts,shapes=shapes,channels=chs,fullWeights=ws);rt['m_BlendShapeWeights']=[0.]*len(chs)
    while len(rt['m_Materials'])<len(subs):rt['m_Materials'].append(dict(rt['m_Materials'][0]))

