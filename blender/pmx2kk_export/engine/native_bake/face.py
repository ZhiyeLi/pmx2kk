"""Write only the authored face and neck, with lossless source albedo."""
import sys,json,zipfile,zlib
from pathlib import Path
import numpy as np
from PIL import Image
from . import mesh_payload as mp
import UnityPy
from UnityPy.enums import TextureFormat
def write(base,source_mod):
 B=Path(base)
 spec=json.loads((B/'assets/assets.json').read_text());item=next(x for x in spec['items'] if x['kind']=='face');key=spec['key']
 with zipfile.ZipFile(source_mod) as z:env=UnityPy.load(z.read('abdata/chara/pmx2kk/'+key+'/face.unity3d'))
 # KKS bundles contain several stock heads with identical transform names.
 # Resolve only the exported prefab, not the first renderer in the whole CAB.
 go=next(o for o in env.objects if o.type.name=='GameObject' and o.read().m_Name=='p_'+key+'_face')
 root=next(p.component.deref() for p in go.read().m_Component if p.component.deref().type.name=='Transform')
 transforms={};renderers=[]
 def visit(t):
  d=t.read();g=d.m_GameObject.read();transforms[g.m_Name]=t.path_id
  renderers.extend(p.component.deref() for p in g.m_Component if p.component.deref().type.name=='SkinnedMeshRenderer')
  for child in d.m_Children:visit(child.deref())
 visit(root)
 renderer=next(o for o in renderers if o.read().m_GameObject.read().m_Name=='cf_O_face')
 rt=renderer.read_typetree();mesh=renderer.read().m_Mesh;mt=mesh.read_typetree();m=mp.read(item['file']);v=m['vertices'];nv=len(v);modern='m_Skin' not in mt
 rt['m_Bones']=[{'m_FileID':0,'m_PathID':transforms[name]} for name in item['bones']]
 mt['m_BindPose']=[{f'e{r}{c}':float(a[r,c]) for r in range(4) for c in range(4)} for a in m['binds']]
 mt['m_BoneNameHashes']=[zlib.crc32(n.encode()) for n in item['bones']]
 mt['m_Skin']=[{**{'boneIndex['+str(j)+']':int(row['ids'][j]) for j in range(4)},**{'weight['+str(j)+']':float(row['weights'][j]) for j in range(4)}} for row in v]
 mt['m_Name']='PM51_face_'+key
 old_vd=mt['m_VertexData'];old_nv=old_vd['m_VertexCount'];old_channels=old_vd['m_Channels'];old_stride=max(c['offset']+c['dimension']*4 for c in old_channels if c['stream']==0 and c['dimension'])
 data=np.zeros((nv,12),dtype='<f4');data[:,:8]=v['v'];data[:,8]=1;data[:,11]=-1
 if old_channels[7]['stream']==0 and old_channels[7]['format']==0:
  for i in range(old_nv):data[i,8:12]=np.frombuffer(old_vd['m_DataSize'],dtype='<f4',count=4,offset=i*old_stride+old_channels[7]['offset'])
 channels=[dict(stream=0,offset=0,format=0,dimension=0) for _ in range(8)]
 for i,offset,size in ((0,0,3),(1,12,3),(3,24,2),(7,32,4)):channels[i].update(offset=offset,dimension=size)
 mt['m_VertexData']=dict(m_CurrentChannels=139,m_VertexCount=nv,m_Channels=channels,m_DataSize=data.tobytes())
 lo=v['v'][:,:3].min(0);hi=v['v'][:,:3].max(0)
 xyz=lambda a:dict(zip(('x','y','z'),map(float,a)))
 bounds=dict(m_Center=xyz((lo+hi)/2),m_Extent=xyz((hi-lo)/2))
 mt['m_LocalAABB']=bounds
 submeshes=[];index_buffer=[];offset=0
 for tri in m['triangles']:
  assert not len(tri) or tri.min()>=0 and tri.max()<nv<65536
  minimum=int(tri.min()) if len(tri) else 0;maximum=int(tri.max()) if len(tri) else -1
  submeshes.append(dict(firstByte=offset,indexCount=len(tri),topology=0,firstVertex=minimum,vertexCount=maximum-minimum+1,localAABB=bounds))
  index_buffer.append(np.asarray(tri,dtype='<u2').tobytes());offset+=len(tri)*2
 mt['m_SubMeshes']=submeshes;mt['m_IndexBuffer']=b''.join(index_buffer)
 from .blend_shapes import serialize
 serialize(mt,m)
 if modern:
  from .modern_mesh import geometry
  mt.pop('m_Skin',None);geometry(mt,rt,m,item['bones'])
 mesh.deref().save_typetree(mt);renderer.save_typetree(rt)
 for i,material in enumerate(renderer.read().m_Materials):
  for name,slot in material.read().m_SavedProperties.m_TexEnvs:
   if name=='_MainTex' and item['textures'][i]:
    texture=slot.m_Texture.read()
    with Image.open(item['textures'][i]) as image:
     texture.set_image(image.convert('RGBA'),target_format=TextureFormat.RGBA32)
    texture.save()
 out=Path(spec['bundle'])/'face.unity3d';out.write_bytes(env.file.save());print(out)
