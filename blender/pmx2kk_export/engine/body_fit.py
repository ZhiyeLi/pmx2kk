"""Source-measured axial skeleton fit and native/ABMX body surface fit."""
from pathlib import Path
import numpy as np,re
from core import map_bones,read_json,write_json
from proportions import measurements
from body_sections import frame,definitions

def skeletal_fit(report,recipe,model,head_report):
 mapping,anchors,missing=map_bones(report['bones'],recipe.get('bone_overrides'))
 if missing:raise ValueError('Missing anatomy anchors: '+str(missing))
 source={n:np.array(next(b['head'] for b in report['bones'] if b['name']==a))[[0,2,1]]*[-1,1,-1] for n,a in anchors.items()};native=np.full(model.count,.5);baseline=model.pose(native);ids=model.ids
 points={n:baseline[i,:3,3] for n,i in ids.items()}
 height=lambda q:q['cf_j_head'][1]-(q['cf_j_foot_L'][1]+q['cf_j_foot_R'][1])/2
 scale=height(points)/height(source);target={k:v*scale for k,v in measurements(source).items()};mods={}
 def pose():return model.pose(native,mods)
 def length(world,a,b):return np.linalg.norm(world[ids[b],:3,3]-world[ids[a],:3,3])
 def scale_bone(name,desired):
  mods.setdefault(name,{})['scale']=mods.get(name,{}).get('scale',[1.,1.,1.]);world=pose();current=np.linalg.norm(world[ids[name],:3,:3],axis=0);mods[name]['scale']=(np.array(mods[name]['scale'])*desired/current).tolist()
 def axial(name,end,desired):
  vector=baseline[ids[end],:3,3]-baseline[ids[name],:3,3];local=np.linalg.solve(baseline[ids[name],:3,:3],vector);axis=int(abs(local).argmax());desired_scales=np.linalg.norm(baseline[ids[name],:3,:3],axis=0);desired_scales[axis]*=desired/np.linalg.norm(vector);scale_bone(name,desired_scales)
 def move(name,desired):
  world=pose();parent=model.parent[ids[name]];shift=np.linalg.solve(world[parent,:3,:3],np.asarray(desired)-world[ids[name],:3,3]);mods.setdefault(name,{})['position']=(np.array(mods.get(name,{}).get('position',[0,0,0]))+shift).tolist()
 # Internal PMX spine bones are rig conventions, not matching KK anatomy points.
 # Preserve native torso subdivision and fit the external neck-to-hip span.
 hip=(points['cf_j_thigh00_L']+points['cf_j_thigh00_R'])/2;torso_axis=int(abs(np.linalg.solve(baseline[ids['cf_j_spine01'],:3,:3],points['cf_j_neck']-hip)).argmax());s=np.ones(3);s[torso_axis]=target['torso']/np.linalg.norm(points['cf_j_neck']-hip);mods['cf_j_spine01']={'scale':s.tolist()}
 for side in ['L','R']:
  axial('cf_j_arm00_'+side,'cf_j_forearm01_'+side,target['upper_arm']);axial('cf_j_forearm01_'+side,'cf_j_hand_'+side,target['forearm']);axial('cf_j_thigh00_'+side,'cf_j_leg01_'+side,target['thigh']);axial('cf_j_leg01_'+side,'cf_j_foot_'+side,target['shin'])
  # Hand width and length are independent, measured in this source.
  hand='cf_j_hand_'+side;ratio=target['palm_width']/measurements(points)['palm_width'];desired=np.linalg.norm(baseline[ids[hand],:3,:3],axis=0)*ratio
  middle='cf_j_middle01_'+side
  if middle in source:
   direction=points[middle]-points[hand];axis=int(abs(np.linalg.solve(baseline[ids[hand],:3,:3],direction)).argmax());desired[axis]=np.linalg.norm(baseline[ids[hand],:3,axis])*np.linalg.norm(source[middle]-source[hand])*scale/np.linalg.norm(direction)
  scale_bone(hand,desired)
  axial('cf_j_foot_'+side,'cf_j_toes_'+side,target['foot'])
 axial('cf_j_neck','cf_j_head',target['neck'])
 world=pose();head_position=world[ids['cf_j_head'],:3,3].copy();offset=head_position-source['cf_j_head']*scale
 for name in ['cf_j_neck','cf_j_head']+[f'cf_j_{part}_{side}' for part in ['arm00','thigh00'] for side in ['L','R']]:move(name,source[name]*scale+offset)
 # A native rest arm direction changes pose, not segment lengths or thickness.
 for side in ['L','R']:
  for a,b,key in [('arm00','forearm01','upper_arm'),('forearm01','hand','forearm'),('thigh00','leg01','thigh'),('leg01','foot','shin')]:
   a='cf_j_'+a+'_'+side;b='cf_j_'+b+'_'+side;world=pose();direction=points[b]-points[a];direction/=np.linalg.norm(direction);move(b,world[ids[a],:3,3]+direction*target[key])
  foot='cf_j_foot_'+side;toe='cf_j_toes_'+side;world=pose();move(toe,world[ids[foot],:3,3]+(source[toe]-source[foot])*scale)
 world=pose();old_y=(points['cf_j_foot_L'][1]+points['cf_j_foot_R'][1])/2;new_y=(world[ids['cf_j_foot_L'],1,3]+world[ids['cf_j_foot_R'],1,3])/2;move('cf_j_hips',world[ids['cf_j_hips'],:3,3]+[0,old_y-new_y,0])
 world=pose();hn=head_report;old=np.array(hn['scales'])[[0,2,1]];desired=scale/old;scale_bone('cf_s_head',desired);world=pose();source_head_blender=np.array(next(b['head'] for b in report['bones'] if b['name']==anchors['cf_j_head']));local_head=(source_head_blender*np.array(hn['scales'])+np.array(hn['offset']))[[0,2,1]]*[-1,1,-1];actual=(world[ids['cf_s_head']]@np.r_[local_head,1])[:3];move('cf_s_head',world[ids['cf_s_head'],:3,3]+world[ids['cf_j_head'],:3,3]-actual)
 world=pose();offset=world[ids['cf_j_head'],:3,3]-source['cf_j_head']*scale;after=measurements({n:world[i,:3,3] for n,i in ids.items()});before=measurements(points);keys=['upper_arm','forearm','palm_width','thigh','shin','shoulder_width','hip_width','torso','neck','foot']
 return dict(schema=1,space='unity-parent-local',source_sha256=recipe['identity']['source_sha256'],method='current source lengths / axial-only limb scaling / native torso subdivision / explicit joint positions',modifiers=[dict(bone=n,**m) for n,m in mods.items()],uniform_source_scale=float(scale),source_uniform_offset=offset.tolist(),torso_source_similarity=True,body_parameters=native.tolist(),metrics=[dict(metric=k,target=target[k],before=before[k],predicted=after[k],before_error_percent=100*(before[k]/target[k]-1),predicted_error_percent=100*(after[k]/target[k]-1)) for k in keys],scope='skeletal fit before measured body surface refinement',game_verified=False)

def native_masks(model):
 groups=[]
 for n in [model.names[i] for i in model.body_bones]:
  seen=set()
  while n in model.ids and n not in seen:
   seen.add(n)
   if re.match(r'cf_j_(arm00|forearm01|hand|thigh00|leg01|foot)_[LR]$',n) or n in ['cf_j_hips','cf_j_waist01','cf_j_spine01','cf_j_spine02','cf_j_spine03','cf_j_neck','cf_j_head']:break
   n=model.rows[n]['parent']
  groups.append(n)
 return groups

def fast_section(points,tri,center,axis,u,v):
 q=points[tri];d=(q-center)@axis;cross=(d.min(1)<0)&(d.max(1)>0);q=q[cross];d=d[cross];cuts=[]
 for a,b in [(0,1),(1,2),(2,0)]:
  keep=d[:,a]*d[:,b]<0
  if keep.any():cuts.append(q[keep,a]+(q[keep,b]-q[keep,a])*(d[keep,a]/(d[keep,a]-d[keep,b]))[:,None])
 if not cuts:return None
 cuts=np.concatenate(cuts);return np.array([np.ptp(cuts@u),np.ptp(cuts@v)])

def fit_surface(model,profile,source_sections):
 base_mods={m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']};parameters=np.full(model.count,.5);world=model.pose(parameters,base_mods);points={n:world[i,:3,3] for n,i in model.ids.items()};defs={r['name']:r for r in definitions(points)};groups=native_masks(model);targets=[]
 for row in source_sections:
  if row['geometry'] is None or row['name'].startswith('neck_'):continue
  definition=defs[row['name']];axis,u,v=frame(definition['a'],definition['b'],definition['torso']);center=definition['a']+(definition['b']-definition['a'])*definition['fraction'];group=np.array([n in definition['bones'] for n in groups]);strength=(group[model.indices]*model.weights).sum(1);tri=model.triangles[strength[model.triangles].mean(1)>.4];target=np.array([row['geometry']['width'],row['geometry']['depth']])*profile['uniform_source_scale'];targets.append(dict(name=row['name'],tri=tri,center=center,axis=axis,u=u,v=v,target=target,evidence=row['evidence'],weight=1. if row['evidence']=='skin material' else .45 if row['evidence']=='body material proxy' else .7))
 neutral=model.mesh(parameters,base_mods);targets=[r for r in targets if fast_section(neutral,r['tri'],r['center'],r['axis'],r['u'],r['v']) is not None]
 if len(targets)<6:raise ValueError('Too few reliable body cross-sections; cannot infer the hidden body')
 native_controls=list(range(4,11))+list(range(14,44));extra=[]
 for label,pattern,axes in [('upper_arm',r'cf_s_arm0[123]_[LR]$',[1,2]),('forearm',r'cf_s_forearm0[12]_[LR]$',[1,2]),('torso_lower',r'cf_s_spine01$',[0,2]),('torso_middle',r'cf_s_spine02$',[0,2]),('torso_upper',r'cf_s_spine03$',[0,2]),('waist_upper',r'cf_s_waist01$',[0,2]),('waist_lower',r'cf_s_waist02$',[0,2]),('thigh',r'cf_s_thigh0[123]_[LR]$',[0,2]),('calf',r'cf_s_leg0[123]_[LR]$',[0,2])]:
  names=[n for n in model.names if re.match(pattern,n)]
  if names:
   for axis in axes:extra.append(dict(label=label,axis=axis,bones=names))
 n=len(native_controls);x=np.zeros(n+len(extra));lower=np.r_[np.full(n,-.5),np.full(len(extra),np.log(.55))];upper=np.r_[np.full(n,.5),np.full(len(extra),np.log(1.6))]
 def decode(x):
  values=parameters.copy();values[native_controls]+=(x[:n]);mods={k:dict(v) for k,v in base_mods.items()}
  for value,control in zip(x[n:],extra):
   for bone in control['bones']:
    current=dict(mods.get(bone,{}));s=list(current.get('scale',[1.,1.,1.]));s[control['axis']]*=float(np.exp(value));current['scale']=s;mods[bone]=current
  return values,mods
 def evaluate(x):
  values,mods=decode(x);v=model.mesh(values,mods);measured=[]
  for r in targets:
   value=fast_section(v,r['tri'],r['center'],r['axis'],r['u'],r['v']);measured.append(value if value is not None else r['target']*5)
  return np.array(measured)
 target=np.array([r['target'] for r in targets]);weight=np.array([r['weight'] for r in targets])[:,None]
 envelope=np.array([r['evidence']=='clothed envelope' for r in targets])
 def residual(x):
  error=np.log(np.maximum(evaluate(x),1e-6)/target);error[envelope]=np.maximum(error[envelope],0)
  return np.r_[(error*weight).ravel(),x[:n]*.04,x[n:]*.18]
 history=[]
 for iteration in range(22):
  r=residual(x);loss=float(r@r);history.append(loss);jac=np.column_stack([(residual(x+np.eye(len(x))[i]*.002)-r)/.002 for i in range(len(x))]);step=np.linalg.solve(jac.T@jac+np.eye(len(x))*.001,-jac.T@r);accepted=False
  for alpha in [1,.5,.25,.125,.0625]:
   trial=np.clip(x+alpha*step,lower,upper);rr=residual(trial)
   if rr@rr<loss:x=trial;accepted=True;break
  if not accepted or np.linalg.norm(alpha*step)<1e-4:break
 values,mods=decode(x);before=evaluate(np.zeros_like(x));after=evaluate(x);profile['body_parameters']=values.tolist();profile['modifiers']=[dict(bone=k,**v) for k,v in mods.items()];profile['surface_fit']=dict(method='measured source closed sections / calibrated native body LBS / bounded native sliders and radial skin bones',loss_history=history,sections=[dict(name=r['name'],evidence=r['evidence'],target=r['target'].tolist(),before=a.tolist(),predicted=b.tolist(),relative_error=(b/r['target']-1).tolist()) for r,a,b in zip(targets,before,after)],native_parameters_solved=native_controls,radial_controls=extra,unobserved_sections=[r['name'] for r in source_sections if r['geometry'] is None],hidden_body_claim='Explicit skin sections are observations; generic body materials are uncertain proxies; clothing only supplies upper bounds. Missing geometry is not claimed recovered.')
 return profile
