"""Measure separate ocular surfaces and project PMX detail into native deforming UVs."""
from pathlib import Path
import struct,numpy as np
from core import read_json,write_json

def pixels(path):
 try:
  from PIL import Image
  return np.asarray(Image.open(path).convert('RGBA'),dtype=float)[::-1]/255
 except ImportError:
  import bpy
  image=bpy.data.images.load(str(path),check_existing=False);image.colorspace_settings.name='Non-Color';w,h=image.size
  result=np.array(image.pixels[:]).reshape(h,w,4);bpy.data.images.remove(image);return result

def save_pixels(path,data):
 try:
  from PIL import Image
  Image.fromarray(np.rint(np.clip(data[::-1],0,1)*255).astype('uint8')).save(path)
 except ImportError:
  import bpy
  h,w=data.shape[:2];image=bpy.data.images.new(Path(path).stem,width=w,height=h,alpha=True)
  image.colorspace_settings.name='Non-Color';image.pixels.foreach_set(np.asarray(data,dtype=np.float32).ravel());image.filepath_raw=str(path);image.file_format='PNG';image.save();bpy.data.images.remove(image)

def sample(image,uv):
 h,w=image.shape[:2];xy=np.clip(uv*[w,h]-.5,0,[w-1,h-1]);lo=xy.astype(int);hi=np.minimum(lo+1,[w-1,h-1]);d=xy-lo
 return ((image[lo[:,1],lo[:,0]]*(1-d[:,0,None])+image[lo[:,1],hi[:,0]]*d[:,0,None])*(1-d[:,1,None])+(image[hi[:,1],lo[:,0]]*(1-d[:,0,None])+image[hi[:,1],hi[:,0]]*d[:,0,None])*d[:,1,None])

def components(m):
 v=np.array(m['vertices']);adj=[set() for _ in v]
 for poly in m['polygons']:
  for a,b in zip(poly,poly[1:]+poly[:1]):adj[a].add(b);adj[b].add(a)
 seen=set();result=[]
 for start in range(len(v)):
  if start in seen:continue
  todo=[start];seen.add(start);ids=[]
  while todo:
   a=todo.pop();ids.append(a)
   for b in adj[a]-seen:seen.add(b);todo.append(b)
  if len(ids)>3:result.append(np.array(ids))
 return result

def is_iris_layer(m):
 # Principal iris controls dimensions; auxiliary highlights only affect color.
 name=m['name'].lower()
 if any(n in name for n in ['眼白','sclera','white']):return False
 return m['role']=='IRIS' or m.get('iris_layer',False) or (m['role']=='FACE_DETAIL' and (name in ['eye','eyes','瞳','瞳孔'] or any(n in name for n in ['眼睛','瞳孔','iris','眼高光','eye_highlight'])))

def source_features(target,include_iris_layers=False):
 irises=[m for m in target['meshes'] if m['role']=='IRIS'];v=np.concatenate([m['vertices'] for m in irises]);features={k:[] for k in ['iris','sclera','brow','lash']}
 for m in target['meshes']:
  name=m['name'].lower();points=np.array(m['vertices']);groups=[]
  if m['role']=='IRIS' or (include_iris_layers and is_iris_layer(m)):groups=[('iris',np.arange(len(points)))]
  elif any(n in name for n in ['眼白','sclera','white']):groups=[('sclera',np.arange(len(points)))]
  elif any(n in name for n in ['眉','睫','brow','lash','eyeline']):
   for ids in components(m):
    q=points[ids];side=-1 if q[:,0].mean()<0 else 1;eye=v[v[:,0]*side>0];center=(eye.min(0)+eye.max(0))/2;size=np.ptp(eye,axis=0)
    kind='brow' if q[:,1].min()>center[1]+size[1]*.55 else 'lash'
    if q[:,2].mean()>center[2]-.04:groups.append((kind,ids))
  for kind,ids in groups:
   allowed=set(ids);tri=[];uv=[]
   for poly,puv in zip(m['polygons'],m['polygon_uvs']):
    if poly[0] not in allowed:continue
    for i in range(1,len(poly)-1):tri.append([poly[0],poly[i],poly[i+1]]);uv.append([puv[0],puv[i],puv[i+1]])
   features[kind].append(dict(vertices=points,triangles=np.array(tri),uv=np.array(uv),texture=m['texture'],dark=kind in ['lash','brow']))
 return features

def bary_samples(tri,divisions=8):
 bary=np.array([[1-(a+b)/divisions,a/divisions,b/divisions] for a in range(divisions+1) for b in range(divisions+1-a)])
 return np.repeat(tri,len(bary),axis=0),np.tile(bary,(len(tri),1))

def source_cloud(rows):
 clouds=[]
 for row in rows:
  tri,bary=bary_samples(row['triangles']);uv=np.repeat(row['uv'],len(tri)//len(row['triangles']),axis=0)
  mapped=np.sum(uv*bary[:,:,None],axis=1);rgba=sample(pixels(row['texture']),mapped)
  valid=rgba[:,3]>.5
  if row['dark']:valid &= rgba[:,:3].max(1)<.65
  points=np.sum(row['vertices'][tri]*bary[:,:,None],axis=1);clouds.append(points[valid])
 return np.concatenate(clouds) if clouds else np.empty((0,3))

def read_uv(path):
 with open(path,'rb') as f:
  magic,count=struct.unpack('<ii',f.read(8))
  if magic!=20261129:raise ValueError('Unexpected eye UV calibration')
  return np.frombuffer(f.read(),dtype='<f4').reshape(count,2).astype(float)

def native_cloud_map(rig,directory,name,alpha_path=None):
 uv=read_uv(Path(directory)/('actual.bin.'+name+'.uv'));tri,bary=bary_samples(rig.models[name]['triangles'])
 rgba=sample(pixels(alpha_path or Path(directory)/('actual.bin.'+name+'_MainTex.png')),np.sum(uv[tri]*bary[:,:,None],axis=1))
 keep=rgba[:,3]>.5;tri,bary=tri[keep],bary[keep]
 if len(tri)>900:
  ids=np.linspace(0,len(tri)-1,900,dtype=int);tri,bary=tri[ids],bary[ids]
 return dict(tri=tri,bary=bary)

def mapped_points(v,m):return np.sum(v[m['tri']]*m['bary'][:,:,None],axis=1)

def statistics(v):
 if len(v)<4:return None
 lo=np.quantile(v,.005,axis=0);hi=np.quantile(v,.995,axis=0)
 return dict(width=float(hi[0]-lo[0]),height=float(hi[1]-lo[1]),center=((lo+hi)/2).tolist(),samples=len(v))

def project(rows,vertices,triangles,uv,size=512):
 # For each native UV texel, locate its actual posed head-space position.
 xy=[];points=[]
 for tri in triangles:
  u=uv[tri]*size;lo=np.maximum(np.floor(u.min(0)).astype(int),0);hi=np.minimum(np.ceil(u.max(0)).astype(int),size-1)
  if np.any(hi<lo):continue
  x,y=np.meshgrid(np.arange(lo[0],hi[0]+1),np.arange(lo[1],hi[1]+1));q=np.column_stack([x.ravel()+.5,y.ravel()+.5]);matrix=np.column_stack([u[1]-u[0],u[2]-u[0]])
  if abs(np.linalg.det(matrix))<1e-9:continue
  ab=(q-u[0])@np.linalg.inv(matrix).T;weights=np.column_stack([1-ab.sum(1),ab]);valid=(weights.min(1)>=-1e-6)
  xy.append(np.column_stack([x.ravel(),y.ravel()])[valid]);points.append(weights[valid]@vertices[tri])
 xy=np.concatenate(xy);points=np.concatenate(points);color=np.zeros((len(points),4));depth=np.full(len(points),-np.inf)
 for row in rows:
  image=pixels(row['texture'])
  for tri,source_uv in zip(row['triangles'],row['uv']):
   vv=row['vertices'][tri];lo=vv[:,:2].min(0);hi=vv[:,:2].max(0)
   ids=np.where(np.all((points[:,:2]>=lo)&(points[:,:2]<=hi),axis=1))[0]
   if not len(ids):continue
   matrix=np.column_stack([vv[1,:2]-vv[0,:2],vv[2,:2]-vv[0,:2]])
   if abs(np.linalg.det(matrix))<1e-12:continue
   ab=(points[ids,:2]-vv[0,:2])@np.linalg.inv(matrix).T;weights=np.column_stack([1-ab.sum(1),ab]);valid=weights.min(1)>=-1e-5;ids=ids[valid];weights=weights[valid]
   rgba=sample(image,weights@source_uv);z=weights@vv[:,2];keep=(rgba[:,3]>.001)&(z>=depth[ids]-1e-6)
   if row['dark']:keep &= rgba[:,:3].max(1)<.65
   ids=ids[keep];color[ids]=rgba[keep];depth[ids]=z[keep]
 output=np.zeros((size,size,4));output[xy[:,1],xy[:,0]]=color
 return output

def project_job(target,rig,x,directory,job,include_ink=False):
 features=source_features(target);iris_layers=source_features(target,include_iris_layers=True)['iris'];posed=rig.pose(x);out={};measure={};masks={}
 for kind,name,label in [('iris','cf_Ohitomi_L02','L'),('iris','cf_Ohitomi_R02','R'),('brow','cf_O_mayuge','brow'),('lash','cf_O_eyeline','lash')]:
  if kind in ['brow','lash'] and not include_ink:continue
  if not features[kind]:continue
  uv=read_uv(Path(directory)/('actual.bin.'+name+'.uv'))
  primary=project(features[kind],posed[name],rig.models[name]['triangles'],uv)
  rgba=project(iris_layers,posed[name],rig.models[name]['triangles'],uv) if kind=='iris' and len(iris_layers)>len(features[kind]) else primary
  if kind=='iris':
   mask=Path(job)/('eye-principal-'+label+'.png');save_pixels(mask,primary);masks[label]=str(mask)
  if (rgba[:,:,3]>.5).sum()<20:raise ValueError('Eye detail projection produced an empty texture: '+kind)
  path=Path(job)/('eye-refined-'+label+'.png');save_pixels(path,rgba);out[label]=str(path)
 for kind,rows in features.items():
  cloud=source_cloud(rows);measure[kind]={}
  for side,label in [(-1,'L'),(1,'R')]:measure[kind][label]=statistics(cloud[cloud[:,0]*side>0])
 write_json(Path(job)/'eye-measurements.json',dict(source=measure,method='separate connected components; source UV/alpha/dark-ink measurements; posed native iris UV projection',texture_paths=out,principal_iris_masks=masks))
 return out
