"""Sample native body TRS curves, then compose independent scale contributions."""
import numpy as np
from pathlib import Path
from core import read_json
from body_model import BodyModel,read_body

def rotation_vector(r):
 angle=np.arccos(np.clip((np.trace(r,axis1=-2,axis2=-1)-1)/2,-1,1));axis=np.stack([r[...,2,1]-r[...,1,2],r[...,0,2]-r[...,2,0],r[...,1,0]-r[...,0,1]],axis=-1);factor=np.where(angle<1e-5,.5,angle/(2*np.maximum(np.sin(angle),1e-10)));return axis*factor[...,None]

def rotation_matrix(v):
 t=np.linalg.norm(v,axis=-1);k=np.zeros(v.shape[:-1]+(3,3));k[...,0,1]=-v[...,2];k[...,0,2]=v[...,1];k[...,1,0]=v[...,2];k[...,1,2]=-v[...,0];k[...,2,0]=-v[...,1];k[...,2,1]=v[...,0];return np.eye(3)+np.sinc(t/np.pi)[...,None,None]*k+(.5*np.sinc(t/(2*np.pi))**2)[...,None,None]*(k@k)

class DenseBodyModel(BodyModel):
 def __init__(self,directory,baseline_directory):
  super().__init__(baseline_directory);self.dense_directory=Path(directory);path=self.dense_directory/'trs-response.npz'
  if not path.is_file():self.compile_dense(path)
  data=np.load(path);self.knots=data['knots'];self.position_curve=data['position'];self.scale_curve=data['scale'];self.rotation_curve=data['rotation'];self.base_scale=np.linalg.norm(self.origin[:,:3,:3],axis=1);self.base_rotation=self.origin[:,:3,:3]/self.base_scale[:,None,:]
 def compile_dense(self,path):
  levels=read_json(self.dense_directory/'sample-levels.json');knots=sorted(levels+[.5]);position=[];scale=[];rotation=[];base_scale=np.linalg.norm(self.origin[:,:3,:3],axis=1);base_rotation=self.origin[:,:3,:3]/base_scale[:,None,:]
  for parameter in range(self.count):
   pp=[];ss=[];rr=[]
   for value in knots:
    if value==.5:local=self.origin
    else:
     rows={r['name']:r for r in read_json(self.dense_directory/f'native-{parameter}-{levels.index(value)}.json')['bones']};world=np.array([rows[n]['matrix'] for n in self.names]).reshape(-1,4,4);local=np.array([np.linalg.solve(world[j],world[i]) if j>=0 else world[i] for i,j in enumerate(self.parent)])
    sc=np.linalg.norm(local[:,:3,:3],axis=1);rot=local[:,:3,:3]/sc[:,None,:];pp.append(local[:,:3,3]-self.origin[:,:3,3]);ss.append(sc/base_scale);rr.append(rotation_vector(np.swapaxes(base_rotation,-1,-2)@rot))
   position.append(pp);scale.append(ss);rotation.append(rr)
  np.savez_compressed(path,knots=knots,position=position,scale=scale,rotation=rotation)
 def curve(self,values,parameters):
  x=np.clip(np.asarray(parameters),self.knots[0],self.knots[-1]);i=np.clip(np.searchsorted(self.knots,x,side='right')-1,0,len(self.knots)-2);a=(x-self.knots[i])/(self.knots[i+1]-self.knots[i]);shape=(self.count,)+(1,)*(values.ndim-2);index=np.arange(self.count);return values[index,i]*(1-a.reshape(shape))+values[index,i+1]*a.reshape(shape)
 def local(self,parameters):
  p=self.curve(self.position_curve,parameters).sum(0);s=self.curve(self.scale_curve,parameters).prod(0);r=self.curve(self.rotation_curve,parameters).sum(0);local=self.origin.copy();local[:,:3,3]+=p;local[:,:3,:3]=(self.base_rotation@rotation_matrix(r))*(self.base_scale*s)[:,None,:];return local
