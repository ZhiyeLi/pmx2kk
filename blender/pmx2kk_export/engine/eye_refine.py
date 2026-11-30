"""Local ocular solve; retain the accepted jaw, nose, mouth and body configuration."""
import numpy as np
from eye_features import source_features,source_cloud,native_cloud_map,mapped_points
from facefit import _bounded_quadratic
from face_occlusion import occlusion_system

def front_surface(vertices,triangles,xy):
 v=vertices[triangles];a=v[:,1]-v[:,0];b=v[:,2]-v[:,0];det=a[:,0]*b[:,1]-a[:,1]*b[:,0]
 valid=(abs(det)>1e-10)&(v[:,:,2].min(1)>.035);triangles=triangles[valid];v=v[valid];a=a[valid];b=b[valid];det=det[valid]
 result=[]
 for block in np.array_split(xy,max(1,int(np.ceil(len(xy)/80)))):
  d=block[:,None,:]-v[None,:,0,:2];u=(d[:,:,0]*b[None,:,1]-d[:,:,1]*b[None,:,0])/det;w=(a[None,:,0]*d[:,:,1]-a[None,:,1]*d[:,:,0])/det
  inside=(u>=-1e-6)&(w>=-1e-6)&(u+w<=1+1e-6);z=np.where(inside,v[None,:,0,2]+u*a[None,:,2]+w*b[None,:,2],-np.inf);ids=z.argmax(1);k=np.arange(len(block));bary=np.column_stack([1-u[k,ids]-w[k,ids],u[k,ids],w[k,ids]])
  normal=np.cross(a[ids],b[ids]);normal/=normal[:,2,None];result.append((triangles[ids],bary,normal,z[k,ids],inside.any(1)))
 return tuple(np.concatenate([r[i] for r in result]) for i in range(5))

def refine(target,rig,initial,directory):
 x=np.r_[np.array(initial['face'])-.5,initial['extra']];origin=x.copy();features=source_features(target)
 maps={k:native_cloud_map(rig,directory,n) for k,n in [('brow','cf_O_mayuge'),('lash','cf_O_eyeline'),('sclera','cf_Ohitomi_L'),('sclera_R','cf_Ohitomi_R')]}
 specs=[]
 for kind,name,weight in [('brow','cf_O_mayuge',5.),('lash','cf_O_eyeline',1.),('sclera','cf_Ohitomi_L',1.),('sclera_R','cf_Ohitomi_R',1.)]:
  cloud=source_cloud(features[kind.split('_')[0]])
  for sign in [-1,1]:
   source=cloud[cloud[:,0]*sign>0]
   if len(source)<5:continue
   specs.append(dict(kind=kind,name=name,sign=sign,source=source,weight=weight))
 baseline=rig.pose(x);protected=np.where((baseline['cf_O_face'][:,1]<.03)|(abs(baseline['cf_O_face'][:,0])>.10)|((abs(baseline['cf_O_face'][:,0])<.025)&(baseline['cf_O_face'][:,1]<.065)))[0]
 # Native brow/eye controls and the five eye-only ABMX controls. Other controls are fixed.
 active=list(range(19,41))+(list(range(52,57)) if initial['mode']=='ABMX' else []);low=origin.copy();high=origin.copy()
 radius=np.full(64,.25);radius[19:24]=.6
 low[active]=np.maximum(np.r_[np.full(52,-.5),np.full(12,-1.5)][active],origin[active]-radius[active])
 high[active]=np.minimum(np.r_[np.full(52,.5),np.full(12,2.5)][active],origin[active]+radius[active])
 source_pupil=source_cloud(features['iris']);source_pupil=source_pupil[np.linspace(0,len(source_pupil)-1,200,dtype=int)]
 skin=next(m for m in target['meshes'] if m['role']=='FACE');from facefit import triangles
 _,_,_,depth,covered=front_surface(np.array(skin['vertices']),triangles(skin['polygons']),source_pupil[:,:2]);source_pupil=source_pupil[(~covered)|(source_pupil[:,2]>=depth-.0002)]
 def system(x,jacobian):
  response=rig.response(x,jacobian);aa=[];bb=[];metrics={}
  for spec in specs:
   model=response[spec['name']];m=maps[spec['kind']];base=mapped_points(model['base'],m)
   delta=np.sum(model['delta'][m['tri']]*m['bary'][:,:,None,None],axis=1);points=base+delta@x if jacobian else base
   ids=np.where(points[:,0]*spec['sign']>0)[0]
   if len(ids)<5:continue
   q=points[ids];desired=[];chosen=[]
   for axis in [0,1]:
    order=np.argsort(q[:,axis]);chosen.extend([(ids[order[int(len(order)*.005)]],axis),(ids[order[min(len(order)-1,int(len(order)*.995))]],axis)])
    desired.extend(np.quantile(spec['source'][:,axis],[.005,.995]))
   current=np.array([points[i,c] for i,c in chosen]);d=np.stack([delta[i,c] for i,c in chosen]);error=current-np.array(desired)
   scale=np.sqrt(spec['weight']/4);aa.append(d*scale);bb.append((d@x-error)*scale if jacobian else -error*scale)
   metrics[spec['kind']+str(spec['sign'])]=float(np.sqrt(np.mean(error**2)))
  face=response['cf_O_face'];pos=face['base']+face['delta']@x if jacobian else face['base'];d=face['delta'][protected].reshape(-1,64);error=(pos[protected]-baseline['cf_O_face'][protected]).ravel();weight=np.sqrt(200/len(protected));aa.append(d*weight);bb.append((d@x-error)*weight if jacobian else -error*weight)
  # Require source-visible iris samples to remain in front of the open facial skin.
  errors=[]
  for side,label in [(-1,'L'),(1,'R')]:
   points=source_pupil[source_pupil[:,0]*side>0];eye=response['cf_Ohitomi_'+label+'02'];ev=eye['base']+eye['delta']@x if jacobian else eye['base']
   ft,fw,fn,fz,fc=front_surface(pos,face['triangles'],points[:,:2]);et,ew,en,ez,ec=front_surface(ev,eye['triangles'],points[:,:2])
   violation=fz-ez+.0004;take=fc&ec&(violation>0)
   if take.any():
    fd=np.einsum('nkcp,nk,nc->np',face['delta'][ft[take]],fw[take],fn[take]);ed=np.einsum('nkcp,nk,nc->np',eye['delta'][et[take]],ew[take],en[take]);d=fd-ed;weight=np.sqrt(60/len(points));aa.append(d*weight);bb.append((d@x-violation[take])*weight if jacobian else -violation[take]*weight)
   errors.extend(np.maximum(np.where(fc&ec,violation,0),0))
  metrics['open_iris_occlusion']=float(max(errors,default=0))
  ca,cb,closed=occlusion_system(rig.response(x,jacobian,True),x if jacobian else np.zeros(64));aa.append(ca);bb.append(cb);metrics.update(closed)
  return np.vstack(aa),np.concatenate(bb),metrics
 def score(x):
  a,b,m=system(x,False);return float(b@b+np.sum(((x-origin)*.0008)**2)),m
 before_cost,before=score(x);cost=before_cost;history=[]
 for iteration in range(18):
  a,b,metrics=system(x,True)
  # Regularize towards the accepted solution, rather than towards neutral sliders.
  a=np.vstack([a,np.eye(64)*.0008]);b=np.r_[b,origin*.0008]
  candidate=_bounded_quadratic(a,b,np.maximum(low,x-.25),np.minimum(high,x+.25),np.zeros(64),x)
  accepted=False
  for step in [1.,.5,.25,.125]:
   trial=x+(candidate-x)*step;newcost,m=score(trial)
   if newcost<cost:x=trial;cost=newcost;accepted=True;break
  history.append(dict(iteration=iteration,cost=cost,accepted=accepted))
  if not accepted or np.max(abs(candidate-x))<1e-5 and step<1:break
 _,after=score(x)
 result=dict(initial);result.update(face=(x[:52]+.5).tolist(),extra=x[52:].tolist(),eye_refinement=dict(before=before,after=after,history=history,active_controls=active,body_unchanged=True),method=initial['method']+'; separate iris/sclera/brow/lash measurements and local ocular refinement')
 return result
