"""Experimental multi-knot native face response and expanded ABMX facial controls."""
from pathlib import Path
import numpy as np
from face_rig import FaceRig,read_rig,matrices

class PrecisionRig(FaceRig):
 def __init__(self,directory,control_file):
  super().__init__(directory,control_file)
  values=[]
  for i in range(52):
   samples=[]
   for k in range(5):
    trs=self.base if k==2 else read_rig(Path(directory)/f'native-{i}-{[0,1,3,4].index(k)}.rig')[2]
    diff=trs-self.base;diff[:,3:6]=(diff[:,3:6]+180)%360-180;samples.append(diff)
   values.append(samples)
  self.knots=np.array(values);d=np.diff(self.knots,axis=1)*4;m=np.zeros_like(self.knots)
  valid=d[:,:-1]*d[:,1:]>0
  m[:,1:-1]=np.where(valid,2*d[:,:-1]*d[:,1:]/np.where(abs(d[:,:-1]+d[:,1:])>1e-14,d[:,:-1]+d[:,1:],1),0)
  m[:,0]=(3*d[:,0]-d[:,1])/2;m[:,-1]=(3*d[:,-1]-d[:,-2])/2
  for a,b in [(0,0),(-1,-1)]:m[:,a]=np.where(m[:,a]*d[:,b]>0,np.sign(d[:,b])*np.minimum(abs(m[:,a]),3*abs(d[:,b])),0)
  self.tangents=m
  self.ext=[]
  for kind,axis,step,ids in self.controls:self.ext.append(dict(kind=kind,axis=axis,step=step,bones=[self.names[i] for i in ids]))
  bones=['cf_J_FaceBase','cf_J_FaceLow_tz','cf_J_Chin_s','cf_J_ChinTip_Base','cf_J_ChinLow','cf_J_MouthBase_ty','cf_J_MouthMove','cf_J_Mouthup','cf_J_MouthLow','cf_J_NoseBase','cf_J_Nose_tip','cf_J_NoseBridge_ty']
  for stem in ['CheekUp_s','CheekLow_s','Mouth','Eye_tx','hitomi_tx','Mayumoto','MayuMid_s','MayuTip_s']+[f'Eye{i:02d}_s' for i in range(1,9)]:bones += ['cf_J_'+stem+'_'+side for side in ['L','R']]
  for bone in bones:
   for axis in range(3):
    if any(c['kind']=='position' and c['axis']==axis and c['bones']==[bone] for c in self.ext):continue
    self.ext.append(dict(kind='position',axis=axis,step=.01,bones=[bone]))
  for side in ['L','R']:
   for axis in range(2):self.ext.append(dict(kind='scale',axis=axis,step=.2,bones=['cf_J_hitomi_tx_'+side]))
  self.control_indices=[(c['kind'],c['axis'],c['step'],[self.indices[n] for n in c['bones']]) for c in self.ext]
  self.count=52+len(self.ext)
 def world(self,x):
  if not hasattr(self,'knots'):return super().world(x)
  xx=np.clip(x[:52]+.5,0,1);i=np.minimum((xx*4).astype(int),3);t=(xx*4-i)[:,None,None];k=np.arange(52)
  v=(2*t**3-3*t**2+1)*self.knots[k,i]+(t**3-2*t**2+t)*self.tangents[k,i]*.25+(-2*t**3+3*t**2)*self.knots[k,i+1]+(t**3-t**2)*self.tangents[k,i+1]*.25
  trs=self.base+v.sum(0)
  for value,(kind,axis,step,ids) in zip(x[52:],self.control_indices):
   if kind=='scale':trs[ids,6+axis]*=1+value*step
   else:trs[ids,axis]+=value*step
  local=matrices(trs);world=np.empty_like(local)
  for i,parent in enumerate(self.parent):world[i]=world[parent]@local[i] if parent>=0 else local[i]
  return world
 def modifiers(self,x):
  result={}
  for value,c in zip(x[52:],self.ext):
   if abs(value)<1e-8:continue
   for bone in c['bones']:
    row=result.setdefault(bone,dict(bone=bone));a=c['axis'];k=c['kind'];v=row.setdefault(k,[1.,1.,1.] if k=='scale' else [0.,0.,0.])
    if k=='scale':v[a]*=1+float(value)*c['step']
    else:v[a]+=float(value)*c['step']
  return list(result.values())
 def response(self,x,jacobian=True,blink=False):
  posed=self.pose(x,blink);count=len(x);shifted=[]
  if jacobian:
   for i in range(count):
    step=-.0005 if i<52 and x[i]>.4995 else .0005
    trial=x.copy();trial[i]+=step;pp=self.pose(trial,blink);shifted.append({n:(pp[n]-posed[n])/step for n in posed})
  result={}
  for n,v in posed.items():
   delta=np.stack([pp[n] for pp in shifted],axis=-1) if jacobian else np.zeros((*v.shape,count));result[n]=dict(base=v-delta@x if jacobian else v,delta=delta,triangles=self.models[n]['triangles'])
  return result
