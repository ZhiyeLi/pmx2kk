"""Move the expression-bearing collar patch into the face's native FBS mesh.

The lower join has identical head motion on both meshes and zero morph delta;
the upper join carries the exact face morph vectors. No per-frame script needed.
"""
import json
from pathlib import Path
import numpy as np
from . import mesh_payload as mp
class cKDTree:
 def __init__(self,points):self.points=np.asarray(points)
 def query(self,points):
  p=np.asarray(points);scalar=p.ndim==1;p=np.atleast_2d(p)
  d=np.sum((p[:,None,:]-self.points[None,:,:])**2,axis=2);ids=np.argmin(d,axis=1);distance=np.sqrt(d[np.arange(len(p)),ids])
  return (distance[0],ids[0]) if scalar else (distance,ids)

def bake(base,items,reference,standard,config,reference_folder,skin_slots):
 out=base/'assets';face_item=next(i for i in items if i['kind']=='face');body_item=next(i for i in items if i['kind']=='body')
 f=mp.read(face_item['file']);b=mp.read(body_item['file']);original_face_count=len(f['vertices'])
 linear=np.load(out/'face-linear.npy')
 f['shapes']=[(n,w,np.einsum('nij,nj->ni',linear,d)) for n,w,d in f['shapes']]
 nodes={n['path']:n for n in standard['nodes']};by_name={n['name']:n for n in standard['nodes']}
 mat=lambda n:np.array(n['world']).reshape(4,4,order='F')
 body_worlds=np.array([mat(by_name[n]) for n in body_item['bones']])
 before=mp.skin(b,body_worlds);bp=mp.points(b,body_worlds)
 bn=np.einsum('nij,nj->ni',np.linalg.inv(before[:,:3,:3]).transpose(0,2,1),b['vertices']['v'][:,3:6]);bn/=np.maximum(np.linalg.norm(bn,axis=1)[:,None],1e-10)
 patch=np.asarray(config['triangles'],dtype=np.int32)
 if not len(patch):
  mp.write(face_item['file'],f)
  report=dict(schema=1,face_original_vertices=original_face_count,face_added_vertices=0,moved_triangles=0,lower_join=[],upper_join=[],reason='Source body has no reconstructed collar')
  (out/'seam-contract.json').write_text(json.dumps(report,indent=2))
  return report
 sub=next(i for i,t in enumerate(b['triangles']) if np.array_equal(t,patch))
 b['triangles'][sub]=np.array([],dtype=np.int32)
 patch_ids=np.unique(patch);remaining=np.unique(np.concatenate(b['triangles']))
 join=np.intersect1d(patch_ids,remaining);assert len(join)>2
 # Blend native neck weights below the new, expression-free boundary.
 influence={int(i):1. for i in join};front=set(map(int,join))
 for strength in (.5,.15):
  near=set()
  for t in np.concatenate(b['triangles']).reshape(-1,3):
   if any(int(x) in front for x in t):near.update(map(int,t))
  near-=influence.keys()
  for i in near:influence[i]=strength
  front=near
 head=body_item['bones'].index('cf_s_head')
 for i,a in influence.items():
  row={head:a}
  for bone,weight in zip(b['vertices']['ids'][i],b['vertices']['weights'][i]):
   row[int(bone)]=row.get(int(bone),0)+float(weight)*(1-a)
  ordered=sorted(((k,v) for k,v in row.items() if v>1e-8),key=lambda kv:-kv[1])[:4];total=sum(w for _,w in ordered)
  b['vertices']['ids'][i]=0;b['vertices']['weights'][i]=0
  for slot,(bone,weight) in enumerate(ordered):b['vertices']['ids'][i,slot]=bone;b['vertices']['weights'][i,slot]=weight/total
 after=mp.skin(b,body_worlds)
 for i in influence:
  b['vertices']['v'][i,:3]=(np.linalg.inv(after[i])@np.r_[bp[i],1])[:3]
  n=after[i,:3,:3].T@bn[i];b['vertices']['v'][i,3:6]=n/np.linalg.norm(n)
 # Match source boundary positions using the same reference-space contract as
 # the old CollarMorph updater, rather than PMX/Unity vertex index assumptions.
 ref_nodes={n['path']:n for n in reference['nodes']}
 ref_body=next(m for m in reference['meshes'] if m['name'].startswith('PMX2KK_body'))
 rb=mp.read(reference_folder/ref_body['file'])
 rb_mats=np.array([mat(ref_nodes[p]) for p in ref_body['bones']])@rb['binds']
 skin_slots=[i for i in skin_slots if i<len(f['triangles']) and len(f['triangles'][i])]
 if not skin_slots:raise ValueError('No facial skin surface for dynamic seam')
 face_ids=np.unique(np.concatenate([f['triangles'][i] for i in skin_slots]));fp=f['vertices']['v'][:,:3].astype(float)
 tree=cKDTree(fp[face_ids]);morph_map={};maximum_source_gap=0
 for anchor in config['morph_anchors']:
  sm=sum(rb_mats[i]*w for i,w in zip(anchor['bones'],anchor['weights']))
  source=(sm@np.r_[anchor['position'],1])[:3];distance,index=tree.query(source)
  assert distance<1e-4,('source boundary mismatch',distance)
  maximum_source_gap=max(maximum_source_gap,float(distance))
  morph_map[int(anchor['index'])]=(int(face_ids[index]),float(anchor['weight']))
 assert not set(map(int,join)) & set(morph_map),'Moving shape keys on lower join'
 extra=np.zeros(len(patch_ids),dtype=mp.VERTEX);extra['v'][:,:3]=bp[patch_ids];extra['v'][:,3:6]=bn[patch_ids]
 nearest=face_ids[tree.query(bp[patch_ids])[1]];extra['v'][:,6:8]=f['vertices']['v'][nearest,6:8]
 root=face_item['bones'].index('cf_J_N_FaceRoot');extra['ids'][:,0]=root;extra['weights'][:,0]=1
 for j,old in enumerate(patch_ids):
  if int(old) in morph_map:
   source,weight=morph_map[int(old)]
   extra['v'][j,6:8]=f['vertices']['v'][source,6:8]
   n=(1-weight)*extra['v'][j,3:6]+weight*f['vertices']['v'][source,3:6];extra['v'][j,3:6]=n/np.linalg.norm(n)
 new_shapes=[]
 for name,weight,d in f['shapes']:
  add=np.zeros((len(patch_ids),3),dtype=np.float32)
  for j,old in enumerate(patch_ids):
   if int(old) in morph_map:
    source,factor=morph_map[int(old)];add[j]=d[source]*factor
  new_shapes.append((name,weight,np.concatenate([d,add])))
 remap={int(old):original_face_count+j for j,old in enumerate(patch_ids)}
 f['vertices']=np.concatenate([f['vertices'],extra]);f['shapes']=new_shapes
 # Choose the skin material from geometry, not a fixed source part number.
 for tri in patch.reshape(-1,3):
  center=bp[tri].mean(0)
  slot=min(skin_slots,key=lambda s:np.min(np.sum((fp[np.unique(f['triangles'][s][f['triangles'][s]<original_face_count])]-center)**2,axis=1)))
  f['triangles'][slot]=np.r_[f['triangles'][slot],[remap[int(i)] for i in tri]].astype(np.int32)
 mp.write(face_item['file'],f);mp.write(body_item['file'],b);face_item['vertices']=len(f['vertices'])
 pairs=[dict(face=remap[int(i)],body=int(i)) for i in join]
 upper=[dict(face=remap[int(i)],source=source) for i,(source,a) in morph_map.items() if a>=.999]
 report=dict(schema=1,face_original_vertices=original_face_count,face_added_vertices=len(extra),moved_triangles=len(patch)//3,
  lower_join=pairs,upper_join=upper,body_transition_vertices=len(influence),source_boundary_max_error=maximum_source_gap,
  face_bone='cf_J_N_FaceRoot',body_bone='cf_s_head')
 (out/'seam-contract.json').write_text(json.dumps(report,indent=2))
 return report
