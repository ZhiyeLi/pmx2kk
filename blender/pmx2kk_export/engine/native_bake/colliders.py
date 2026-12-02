"""Author model-specific native collision transforms as standard ABMX data.

KK replaces clothing collider lists on load. Its native references remain valid
when the collider transforms themselves are calibrated, so this requires no hook.
"""
import json,sys
from pathlib import Path
import numpy as np
from . import mesh_payload as mp
from card import read_card,write_card,unpack,pack
def fit(workspace,base,reference):
 B=Path(workspace);base=Path(base);reference=Path(reference)
 scene=json.loads((base/'scene.json').read_text());nodes={n['path']:n for n in scene['nodes']}
 cs=json.loads((base/'colliders.json').read_text())['colliders']
 ref=json.loads((reference/'scene.json').read_text());rn={n['path']:n for n in ref['nodes']}
 matrix=lambda n:np.array(n['world']).reshape(4,4,order='F')
 def read_world(s,nodes,folder,predicate):
  mesh=next(m for m in s['meshes'] if predicate(m));data=mp.read(folder/mesh['file'])
  return mp.points(data,[matrix(nodes[p]) for p in mesh['bones']])
 template=read_world(scene,nodes,base,lambda m:m['path'].endswith('/o_body_a'))
 fitted=read_world(ref,rn,reference,lambda m:m['name'].startswith('PMX2KK_body'))[:len(template)]
 face=mp.read(B/'assets/face.bin')['vertices']['v'][:,:3]
 spec=json.loads((B/'assets/assets.json').read_text());sample=[];sample_r=[]
 for item in spec['items']:
  frames={f['name']:f for f in item['frames']}
  for c in item['chains']:
   root=c['root'];wrapper=np.array(frames[c['node']]['world']).reshape(4,4);radius=c['radius']*np.linalg.norm(wrapper[:3,0])
   for f in frames.values():
    parent=f['parent']
    while parent in frames and parent!=root:parent=frames[parent]['parent']
    if parent==root:sample.append(np.array(f['world']).reshape(4,4)[:3,3]);sample_r.append(radius)
 sample=np.asarray(sample).reshape(-1,3);sample_r=np.asarray(sample_r)
 def segment_distance(p,a,b):
  axis=b-a;t=np.clip(((p-a)@axis)/max(float(axis@axis),1e-16),0,1)
  return np.linalg.norm(p-(a+t[:,None]*axis),axis=1)
 def shape(c,world):
  center=np.array(c['center']);a=center.copy();b=center.copy();length=max(0,(c['height']-c['radius'])*.5)
  a[c['direction']]-=length;b[c['direction']]+=length
  return (world@np.r_[a,1])[:3],(world@np.r_[b,1])[:3],c['radius']*np.linalg.norm(world[:3,2])
 card=read_card(B/'corrected.png');ext=unpack(card['blocks']['KKEx']);mods=unpack(ext['KKABMPlugin.ABMData'][1]['boneData']);lookup={r[0]:r for r in mods}
 report=[]
 for c in cs:
  if c['radius']<=0 or c['bound']!=0 or not c['enabled']:continue
  old=matrix(c);inv=np.linalg.inv(old);a,b,r=shape(c,old)
  distances=segment_distance(template,a,b);ids=np.argsort(distances)[:256]
  x=(np.c_[template[ids],np.ones(len(ids))]@inv.T)[:,:3];y=(np.c_[fitted[ids],np.ones(len(ids))]@inv.T)[:,:3]
  w=1/(distances[ids]**2+max(r*.25,.002)**2);w/=w.sum()
  xm=np.sum(x*w[:,None],axis=0);ym=np.sum(y*w[:,None],axis=0)
  variance=np.sum((x-xm)**2*w[:,None],axis=0);covariance=np.sum((x-xm)*(y-ym)*w[:,None],axis=0)
  slope=np.clip((covariance+variance*.05+1e-8)/(variance*1.05+1e-8),.5,2.)
  translation=ym-slope*xm
  if c['name']=='cf_hit_head':
   # The native body has no skull surface. Measure head extent from the source
   # face instead of accidentally fitting the head collider to neck vertices.
   local=(np.c_[face,np.ones(len(face))]@inv.T)[:,:3]
   low,high=np.quantile(local,[.02,.98],axis=0);center=(low+high)/2
   desired_radius=(high[0]-low[0])*.47
   radial=np.clip(desired_radius/max(c['radius'],1e-6),.6,1.8)
   slope=np.ones(3)*radial
   if c['height']>c['radius']:slope[c['direction']]=np.clip((high[1]-low[1])/(c['height']+c['radius']),.6,1.8)
   translation=center-slope*np.asarray(c['center'])
  else:
   perpendicular=[i for i in range(3) if i!=c['direction']]
   slope[2]=min(slope[perpendicular])
  old_pen=np.maximum(0,r+sample_r-segment_distance(sample,a,b))
  def candidate(alpha):
   affine=np.eye(4);affine[:3,:3]=np.diag(1+alpha*(slope-1));affine[:3,3]=alpha*translation
   return old@affine
  def safe(alpha):
   aa,bb,rr=shape(c,candidate(alpha));penetration=np.maximum(0,rr+sample_r-segment_distance(sample,aa,bb))
   return len(penetration)==0 or np.max(penetration-np.maximum(old_pen,.00025))<=.00005
  alpha=1.
  if not safe(alpha):
   lo,hi=0.,1.
   for _ in range(24):
    mid=(lo+hi)/2
    if safe(mid):lo=mid
    else:hi=mid
   alpha=lo
  new=candidate(alpha);parent=matrix(nodes[c['parent']]);local=np.linalg.inv(parent)@old;new_local=np.linalg.inv(parent)@new
  scale_factor=1+alpha*(slope-1);position_delta=new_local[:3,3]-local[:3,3]
  row=lookup.setdefault(c['name'],[c['name'],[[[1.,1.,1.],1.,[0.,0.,0.],[0.,0.,0.]]]])
  for coord in row[1]:coord[0]=(np.array(coord[0])*scale_factor).tolist();coord[2]=(np.array(coord[2])+position_delta).tolist()
  aa,bb,rr=shape(c,new)
  report.append(dict(name=c['name'],fit_fraction=alpha,scale_multiplier=scale_factor.tolist(),position_delta=position_delta.tolist(),
   expected_world=new.flatten(order='F').tolist(),expected_local=new_local.flatten(order='F').tolist(),original_world=old.flatten(order='F').tolist(),
   original_radius=r,fitted_radius=rr,maximum_rest_penetration_before=float(old_pen.max(initial=0)),
   maximum_rest_penetration_after=float(np.maximum(0,rr+sample_r-segment_distance(sample,aa,bb)).max(initial=0))))
 ext['KKABMPlugin.ABMData'][1]['boneData']=pack(list(lookup.values()));card['blocks']['KKEx']=pack(ext);write_card(card,B/'collision-card.png')
 result=dict(schema=1,method='surface-correspondence-native-colliders-via-standard-abmx',rest_samples=len(sample),colliders=report)
 (B/'assets/collision-fit.json').write_text(json.dumps(result,indent=2))
 return result
