"""Measure each source digit and solve its native pivot, direction and length.
A whole-hand similarity is shared by source hand vertices: separate phalanx
translations must not change the authored neutral hand shape.
"""
import numpy as np
from rig_math import unit,palm_frame

DIGITS=('thumb','index','middle','ring','little')

def fit_hands(model,profile,geometry):
 source=geometry['points'];scale=profile['uniform_source_scale'];values=np.array(profile['body_parameters']);mods={m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']};base=model.pose(np.full(model.count,.5));local=model.local(values);initial=model.pose(values,mods);frames={};targets={};segments=[];unsupported=[]
 def pose():return model.pose(values,mods)
 def move(name,point):
  w=pose();i=model.ids[name];parent=model.parent[i];shift=np.linalg.solve(w[parent,:3,:3],point-w[i,:3,3]);m=mods.setdefault(name,{});m['position']=(np.array(m.get('position',[0.,0.,0.]))+shift).tolist()
 for side in ['L','R']:
  required=['cf_j_'+n+'_'+side for n in ['hand','middle01','index01','little01']]
  if any(n not in source for n in required):unsupported.append(dict(side=side,reason='missing palm landmarks'));continue
  before={n:initial[i,:3,3] for n,i in model.ids.items()};hand='cf_j_hand_'+side;origin=before[hand];rotation=palm_frame(before,side)@palm_frame(source,side).T
  transform=np.eye(4);transform[:3,:3]=rotation*scale;transform[:3,3]=origin-transform[:3,:3]@source[hand];frames[side]=transform.tolist()
  palm_ratio=np.linalg.norm(source['cf_j_index01_'+side]-source['cf_j_little01_'+side])*scale/np.linalg.norm(base[model.ids['cf_j_index01_'+side],:3,3]-base[model.ids['cf_j_little01_'+side],:3,3])
  for digit in DIGITS:
   names=['cf_j_'+digit+'0'+str(i)+'_'+side for i in [1,2,3,4]]
   if any(n not in source or n not in model.ids for n in names[:3]) or names[3] not in model.ids:unsupported.append(dict(side=side,digit=digit,reason='incomplete source or target finger chain'));continue
   points=[source[n] for n in names[:3]];axis=unit(points[2]-points[1]);selected=np.array([row.get(names[2],0)>.5 for row in geometry['weights']]);cloud=geometry['vertices'][selected];projection=(cloud-points[2])@axis if len(cloud) else np.array([]);positive=projection[projection>1e-6]
   if len(positive)<4:unsupported.append(dict(side=side,digit=digit,reason='no reliable distal weighted surface'));continue
   distal=float(np.quantile(positive,.99));prior=np.linalg.norm(points[2]-points[1])
   if not .15*prior<distal<2.5*prior:unsupported.append(dict(side=side,digit=digit,reason='ambiguous distal extent',extent=distal,previous_length=float(prior)));continue
   points.append(points[2]+axis*distal);desired=[transform[:3,:3]@q+transform[:3,3] for q in points]
   for name,q in zip(names,desired):targets[name]=q
   for i,name in enumerate(names[:3]):
    index=model.ids[name];child=model.ids[names[i+1]];child_vector=local[child,:3,3];axis_index=int(np.argmax(abs(child_vector)))
    # ABMX rotation is an absolute baseline override and locks native hand
    # animations. Only persistent joint positions/scales belong in the card.
    m=mods.setdefault(name,{});m.pop('rotation',None);m['scale']=[1.,1.,1.]
    w=pose();current=np.linalg.norm(w[index,:3,:3],axis=0);wanted=np.linalg.norm(base[index,:3,:3],axis=0)*palm_ratio;s=wanted/current;m['scale']=s.tolist()
    w=pose();natural=w[index,:3,:3]@child_vector;desired_length=np.linalg.norm(desired[i+1]-desired[i]);m['scale'][axis_index]*=desired_length/max(np.linalg.norm(natural),1e-10)
    move(name,desired[i]);segments.append(dict(bone=name,end=names[i+1],source_length=float(desired_length),before_length=float(np.linalg.norm(initial[child,:3,3]-initial[index,:3,3])),terminal_from_surface=i==2))
   move(names[3],desired[3])
 final=pose();errors=[]
 for row in segments:
  a,b=model.ids[row['bone']],model.ids[row['end']];length=float(np.linalg.norm(final[b,:3,3]-final[a,:3,3]));row['predicted_length']=length;row['relative_error']=length/row['source_length']-1;errors.append(abs(row['relative_error']))
 pivot_error=max((np.linalg.norm(final[model.ids[n],:3,3]-q) for n,q in targets.items()),default=0.)
 if pivot_error>1e-6 or max(errors,default=0)>1e-5:raise ValueError('Per-digit solve did not reach measured pivots')
 profile['modifiers']=[dict(bone=n,**m) for n,m in mods.items()];profile['hand_fit']=dict(method='per-source palm frame / three digit segments / distal weighted surface / native ABMX pivots and axial scales; native animated rotations retained',frames=frames,targets={n:q.tolist() for n,q in targets.items()},segments=segments,maximum_predicted_pivot_error=float(pivot_error),unsupported=unsupported,source_hand_shape='one similarity transform per hand, shared by all source digit influences')
 return profile
