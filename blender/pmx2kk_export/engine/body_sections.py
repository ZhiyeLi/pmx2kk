"""Geometric cross-sections of this source, separating observed skin from clothed proxies."""
from pathlib import Path
import numpy as np,importlib.util,re
from core import map_bones

def frame(a,b,torso=False):
 axis=np.asarray(b)-a;axis/=np.linalg.norm(axis);u=np.array([1.,0,0]) if torso or abs(axis[1])>.8 else np.array([0.,1,0]);u-=axis*np.dot(u,axis);u/=np.linalg.norm(u);v=np.cross(axis,u);return axis,u,v

def section(vertices,triangles,center,axis,u,v,tolerance=2e-6,envelope=False):
 if len(triangles)==0:return None
 q=vertices[triangles];distance=(q-center)@axis;crossing=(distance.min(1)<-tolerance)&(distance.max(1)>tolerance);q=q[crossing];distance=distance[crossing]
 segments=[]
 for points,d in zip(q,distance):
  cuts=[]
  for i,j in [(0,1),(1,2),(2,0)]:
   if d[i]*d[j]<0:cuts.append(points[i]+(points[j]-points[i])*(d[i]/(d[i]-d[j])))
  if len(cuts)==2:segments.append(cuts)
 if not segments:return None
 segments=np.array(segments);projected=np.stack([(segments-center)@u,(segments-center)@v],axis=-1);scale=max(np.ptp(projected.reshape(-1,2),axis=0).max(),.01);eps=max(tolerance,scale*1e-5);keys=np.round(projected.reshape(-1,2)/eps).astype(np.int64);_,idx,inverse=np.unique(keys,axis=0,return_index=True,return_inverse=True);points=projected.reshape(-1,2)[idx];edges={tuple(sorted(pair)) for pair in inverse.reshape(-1,2) if pair[0]!=pair[1]};graph={}
 for a,b in edges:graph.setdefault(a,set()).add(b);graph.setdefault(b,set()).add(a)
 seen=set();loops=[]
 for start in graph:
  if start in seen:continue
  stack=[start];component=set()
  while stack:
   a=stack.pop()
   if a in component:continue
   component.add(a);stack.extend(graph[a]-component)
  seen|=component
  if len(component)<5 or any(len(graph[a])!=2 for a in component):continue
  path=[start];prior=-1;current=start
  for _ in range(len(component)):
   nxt=next(n for n in graph[current] if n!=prior)
   if nxt==start:break
   path.append(nxt);prior,current=current,nxt
  polygon=points[path];area=abs(np.sum(polygon[:,0]*np.roll(polygon[:,1],-1)-polygon[:,1]*np.roll(polygon[:,0],-1)))*.5
  if area<1e-8:continue
  inside=False
  for a,b in zip(polygon,np.roll(polygon,-1,axis=0)):
   if (a[1]>0)!=(b[1]>0) and 0<(b[0]-a[0])*(-a[1])/(b[1]-a[1])+a[0]:inside=not inside
  centroid=polygon.mean(0);extent=np.ptp(polygon,axis=0)
  loops.append(dict(area=area,inside=inside,centroid=centroid,extent=extent,polygon=polygon))
 candidates=[r for r in loops if r['inside']]
 if not candidates:return None
 # An outfit is only an upper bound. Its innermost loop may be an overlapping
 # boot lining, folded hem or decoration, not the anatomical surface. Selecting
 # that loop can collapse an entire limb to fit a small interior cutout.
 chosen=(max if envelope else min)(candidates,key=lambda r:r['area'])
 return dict(width=float(chosen['extent'][0]),depth=float(chosen['extent'][1]),area=float(chosen['area']),center=chosen['centroid'].tolist(),loop_count=len(loops),containing_loops=len(candidates),method=('outermost clothing envelope' if envelope else 'smallest closed cross-section')+' containing anatomical axis')

def source_geometry(recipe,report):
 if recipe.get('source_kind')=='BLENDER_SCENE':
  from scene_input import body_geometry
  return body_geometry(recipe,report)
 spec=importlib.util.spec_from_file_location('pmx2kk_body_reader',str(Path(recipe['mmd'])/'core/pmx/__init__.py'));reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader);model=reader.load(recipe['source']);vertices=np.array([v.co for v in model.vertices])*recipe['settings']['import_scale']*[-1,1,-1];triangles=np.array(model.faces);mapping,anchors,missing=map_bones(report['bones'],recipe.get('bone_overrides'));lookup={}
 for b in report['bones']:
  for name in [b['name'],b.get('original',''),b.get('english','')]:
   if name:lookup[name]=b['name']
 parents={b['name']:b['parent'] for b in report['bones']};native=[]
 for bone in model.bones:
  n=lookup.get(bone.name,lookup.get(bone.name_e));seen=set()
  while n not in mapping and n in parents and n not in seen:seen.add(n);n=parents[n]
  native.append(mapping.get(n,''))
 weights=[]
 for point in model.vertices:
  w=point.weight;values=[1.] if w.type==0 else [w.weights[0],1-w.weights[0]] if w.type==1 else list(w.weights) if w.type==2 else [w.weights.weight,1-w.weights.weight];row={}
  for bid,val in zip(w.bones,values):
   if bid>=0 and val>1e-8:row[native[bid]]=row.get(native[bid],0)+val
  weights.append(row)
 body=[];skin=[];proxy=[];face=[];begin=0;material_by_name={m['name']:m for m in report['materials']}
 for mat in model.materials:
  n=mat.vertex_count//3;ids=np.arange(begin,begin+n);begin+=n;entry=material_by_name.get(mat.name)
  if entry is None or recipe['materials'][entry['id']] not in ['BODY','FACE'] or mat.diffuse[3]<=1e-6:continue
  body.extend(ids)
  if recipe['materials'][entry['id']]=='FACE':face.extend(ids)
  if recipe['materials'][entry['id']]=='FACE' or re.search(r'肌|皮肤|皮膚|skin|手臂',mat.name,re.I):skin.extend(ids)
  elif re.search(r'body|^体$|身体|素体|stocking|タイツ|ストッキング',mat.name,re.I):proxy.extend(ids)
 source={n:np.array(next(b['head'] for b in report['bones'] if b['name']==a))[[0,2,1]]*[-1,1,-1] for n,a in anchors.items()}
 return dict(vertices=vertices,normals=np.array([v.normal for v in model.vertices])*[-1,1,-1],triangles=triangles,face_triangles=np.array(face,dtype=int),body_triangles=np.array(body,dtype=int),skin_triangles=np.array(skin,dtype=int),proxy_triangles=np.array(proxy,dtype=int),weights=weights,points=source)

def definitions(points):
 hip=(points['cf_j_thigh00_L']+points['cf_j_thigh00_R'])/2;neck=points['cf_j_neck'];out=[]
 for fraction in [.12,.22,.32,.42,.52,.62,.72,.82]:out.append(dict(name='torso_'+str(fraction),a=hip,b=neck,fraction=fraction,torso=True,bones=['cf_j_hips','cf_j_waist01','cf_j_spine01','cf_j_spine02','cf_j_spine03']))
 for fraction in [.25,.5,.75]:out.append(dict(name='neck_'+str(fraction),a=points['cf_j_neck'],b=points['cf_j_head'],fraction=fraction,torso=True,bones=['cf_j_neck','cf_j_head']))
 for side in ['L','R']:
  for label,a,b in [('upper_arm','arm00','forearm01'),('forearm','forearm01','hand'),('thigh','thigh00','leg01'),('shin','leg01','foot')]:
   for fraction in [.22,.5,.78]:out.append(dict(name=label+'_'+side+'_'+str(fraction),a=points['cf_j_'+a+'_'+side],b=points['cf_j_'+b+'_'+side],fraction=fraction,torso=False,bones=['cf_j_'+a+'_'+side,'cf_j_'+b+'_'+side]))
 return out

def measure_source(geometry):
 results=[];v=geometry['vertices'];tri=geometry['triangles'];weights=geometry['weights']
 for item in definitions(geometry['points']):
  axis,u,w=frame(item['a'],item['b'],item['torso']);center=item['a']+(item['b']-item['a'])*item['fraction'];strength=np.array([sum(row.get(n,0.) for n in item['bones']) for row in weights]);mask=strength[tri].mean(1)>.4;result=None;kind=None
  for ids,kind in [(geometry['skin_triangles'],'skin material'),(geometry['proxy_triangles'],'body material proxy'),(geometry['body_triangles'],'clothed envelope')]:
   result=section(v,tri[ids[mask[ids]]],center,axis,u,w,envelope=kind=='clothed envelope')
   if result:break
  results.append(dict(name=item['name'],geometry=result,evidence=kind if result else 'missing closed section',fraction=item['fraction'],bones=item['bones'],torso=item['torso']))
 return results
