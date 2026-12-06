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
    aux=m.get('aux',{})
    values={0:('pos',v['v'][:,:3]),1:('normal',v['v'][:,3:6]),2:('tangent',np.tile([1.,0.,0.,-1.],(n,1))),4:('uv',v['v'][:,6:8]),12:('weights',v['weights']),13:('ids',v['ids'])}
    for name,field,channel in [('colors','colors',3),('uv1','uv1',5),('uv2','uv2',6),('tangents','tangent',2)]:
        if len(aux.get(name,[])):
            if len(aux[name])!=n:raise ValueError('Native body auxiliary vertex count changed')
            values[channel]=(field,aux[name])
    dtype=np.dtype([(name,'<u4' if channel==13 else '<f4',array.shape[1]) for channel,(name,array) in sorted(values.items())])
    data=np.zeros(n,dtype=dtype);channels=[dict(stream=0,offset=0,format=0,dimension=0) for _ in range(14)]
    for channel,(name,array) in sorted(values.items()):
        data[name]=array;channels[channel].update(offset=dtype.fields[name][1],format=10 if channel==13 else 0,dimension=array.shape[1])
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
    from .blend_shapes import serialize
    serialize(mt,m);rt['m_BlendShapeWeights']=[0.]*len(m['shapes'])
    while len(rt['m_Materials'])<len(subs):rt['m_Materials'].append(dict(rt['m_Materials'][0]))

