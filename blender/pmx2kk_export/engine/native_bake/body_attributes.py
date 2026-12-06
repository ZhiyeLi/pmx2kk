"""Preserve native body shader inputs through the binary calibration boundary."""
import io,struct,json
from pathlib import Path
import numpy as np

FIELDS=(('uv1',2),('uv2',2),('colors',4),('tangents',4))

def read(path,count):
    f=io.BytesIO(Path(path).read_bytes())
    magic,version,n=struct.unpack('<3i',f.read(12))
    if (magic,version,n)!=(0x35415850,1,count):raise ValueError('Native body auxiliary vertex count changed')
    result={}
    for name,size in FIELDS:
        length=struct.unpack('<i',f.read(4))[0]
        if length not in (0,count):raise ValueError('Native vertex attribute length mismatch: '+name)
        result[name]=np.frombuffer(f.read(length*size*4),dtype='<f4').reshape(length,size).copy()
    if f.tell()!=len(f.getvalue()):raise ValueError('Unexpected native vertex attributes')
    return result

def write(path,aux,count):
    f=io.BytesIO();f.write(struct.pack('<3i',0x35415850,1,count))
    for name,size in FIELDS:
        a=np.asarray(aux.get(name,[]),dtype='<f4').reshape(-1,size)
        if len(a) not in (0,count):raise ValueError('Native vertex attribute length mismatch: '+name)
        f.write(struct.pack('<i',len(a)));f.write(a.tobytes())
    Path(path).write_bytes(f.getvalue())

def from_game(game,vertices):
    """Match the native body's vertex order by count and its entire primary UV."""
    import UnityPy
    from UnityPy.helpers.MeshHelper import MeshHandler
    env=UnityPy.load(str(Path(game)/'abdata/chara/oo_base.unity3d'));candidates=[]
    for obj in env.objects:
        if obj.type.name!='SkinnedMeshRenderer' or obj.read().m_GameObject.read().m_Name!='o_body_a':continue
        mesh=obj.read().m_Mesh.read()
        if mesh.m_VertexData.m_VertexCount!=len(vertices):continue
        handler=MeshHandler(mesh);handler.process()
        uv=np.asarray(handler.m_UV0)
        if uv.shape!=vertices['v'][:,6:8].shape or not np.allclose(uv,vertices['v'][:,6:8],atol=1e-7,rtol=0):continue
        colors=np.asarray(handler.m_Colors,dtype='<f4')
        color_channel=mesh.m_VertexData.m_Channels[3 if len(mesh.m_VertexData.m_Channels)>8 else 2]
        if color_channel.format==2:colors=colors/255.
        candidates.append(dict(uv1=np.asarray(handler.m_UV1,dtype='<f4'),uv2=np.asarray(handler.m_UV2,dtype='<f4'),colors=colors,tangents=np.asarray(handler.m_Tangents,dtype='<f4')))
    if len(candidates)!=1:raise ValueError('无法按完整 UV/顶点顺序匹配原生身体材质通道；请重新配置当前游戏环境')
    return candidates[0]

def restore_bundle(workspace):
    import UnityPy
    from . import mesh_payload as mp
    from .body_bundle import geometry
    from .modern_assets import save
    spec=json.loads((Path(workspace)/'assets/assets.json').read_text())
    item=next(i for i in spec['items'] if i['kind']=='body');body=mp.read(item['file'])
    if not body.get('aux'):raise ValueError('Native body shader attributes missing; recapture the conversion environment')
    path=Path(spec['bundle'])/'body.unity3d';env=UnityPy.load(str(path));count=0
    for obj in env.objects:
        if obj.type.name!='SkinnedMeshRenderer' or obj.read().m_GameObject.read().m_Name!='o_body_a' or not obj.read().m_Mesh.read().m_Name.startswith('PM51_body'):continue
        mesh=obj.read().m_Mesh.deref();mt=mesh.read_typetree();rt=obj.read_typetree()
        geometry(mt,rt,body,item['bones']);save(mesh,mt);save(obj,rt);count+=1
    if count!=2:raise ValueError('Expected native body high/low resources')
    path.write_bytes(env.file.save())
