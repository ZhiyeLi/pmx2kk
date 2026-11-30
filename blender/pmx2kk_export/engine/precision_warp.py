"""Coherent target deformation followed by native/ABMX inverse kinematics."""
import numpy as np,time
from precision_features import mapped,eye_contour
from precision_solver import box_quadratic as _bounded_quadratic

class Warp:
 def __init__(self,source,target,weights=None):
  source=np.array(source);target=np.array(target);weights=np.ones(len(source)) if weights is None else np.array(weights)
  # Merge near-duplicate samples before solving the polyharmonic system.
  _,ix=np.unique(np.round(source,5),axis=0,return_index=True);self.source=source[ix];target=target[ix];weights=weights[ix];n=len(ix)
  k=np.linalg.norm(self.source[:,None]-self.source[None],axis=2);polynomial=np.column_stack([np.ones(n),self.source]);a=np.block([[k-np.diag(.0005/weights),polynomial],[polynomial.T,np.zeros((4,4))]]);self.coefficients=np.linalg.solve(a,np.vstack([target,np.zeros((4,3))]))
 def __call__(self,q):
  return np.column_stack([np.linalg.norm(q[:,None]-self.source[None],axis=2),np.ones(len(q)),q])@self.coefficients

def rays(vertices,triangles,origins,directions):
 t=vertices[triangles];edge1=t[:,1]-t[:,0];edge2=t[:,2]-t[:,0];hits=[];valids=[]
 for oo,dd in zip(np.array_split(origins,8),np.array_split(directions,8)):
  h=np.cross(dd[:,None],edge2[None]);det=np.einsum('ti,nti->nt',edge1,h);safe=np.where(abs(det)>1e-12,det,1e-12);s=oo[:,None]-t[None,:,0];u=np.einsum('nti,nti->nt',s,h)/safe;q=np.cross(s,edge1[None]);v=np.einsum('ni,nti->nt',dd,q)/safe;distance=np.einsum('ti,nti->nt',edge2,q)/safe;ok=(abs(det)>1e-12)&(u>=0)&(v>=0)&(u+v<=1)&(distance>0)&(distance<.22);distance=np.where(ok,distance,-np.inf);r=distance.max(1);valid=np.isfinite(r);hits.append(oo+dd*np.where(valid,r,0)[:,None]);valids.append(valid)
 return np.concatenate(hits),np.concatenate(valids)

def desired_shape(problem):
 rig=problem.rig;zero=np.zeros(rig.count);base=rig.pose(zero);blink=rig.pose(zero,True);face=base['cf_O_face'];f=problem.f;origins=[];directions=[]
 for y in np.linspace(-.025,.15,22):
  for angle in np.linspace(-1.3,1.3,17):origins.append([0,y,0]);directions.append([np.sin(angle),0,np.cos(angle)])
 origins=np.array(origins);directions=np.array(directions);a,av=rays(face,rig.models['cf_O_face']['triangles'],origins,directions);b,bv=rays(f['face'],f['triangles'],origins,directions);valid=av&bv
 eye=(abs(a[:,0])>.018)&(abs(a[:,0])<.1)&(a[:,1]>.044)&(a[:,1]<.108);valid&=~eye
 controls=list(a[valid]);desired=list(b[valid]);weights=[1.]*valid.sum();evidence=dict(radial_surface_pairs=int(valid.sum()))
 for side in ['L','R']:
  name='cf_Ohitomi_'+side;white=base[name];center=(white[:,:2].min(0)+white[:,:2].max(0))/2;c=eye_contour(face,rig.models['cf_O_face']['triangles'],white,rig.models[name]['triangles'],center)
  controls.extend(c['points'][::2]);desired.extend(problem.sources['rim_'+side][::2]);weights.extend([5.]*24)
 # Anchor the skull rear and neck to the accepted body/head attachment.
 fixed=np.where((face[:,2]<.005)|(face[:,1]<-.019)&(face[:,2]<.05)|(face[:,1]>.185))[0];fixed=fixed[np.linspace(0,len(fixed)-1,40,dtype=int)];controls.extend(face[fixed]);desired.extend(face[fixed]);weights.extend([5.]*len(fixed))
 coarse=Warp(controls,desired,weights);mouth=mapped(face,*problem.maps['mouth']);mouth_target=problem.sources['mouth'].copy();mouth_target[:,2]=coarse(mouth)[:,2];controls.extend(mouth[::2]);desired.extend(mouth_target[::2]);weights.extend([5.]*len(mouth[::2]));warp=Warp(controls,desired,weights)
 target={n:warp(v) for n,v in base.items()};closed={n:warp(v) for n,v in blink.items()}
 # Fit brows separately; their colored stroke is a semantic detail, not skin volume.
 for side in [-1,1]:
  ids,bary=problem.maps['brow'];cloud=mapped(target['cf_O_mayuge'],ids,bary);cloud=cloud[cloud[:,0]*side>0];source=problem.sources['brow'];source=source[source[:,0]*side>0];lo=np.quantile(cloud,.01,axis=0);hi=np.quantile(cloud,.99,axis=0);sl=np.quantile(source,.01,axis=0);sh=np.quantile(source,.99,axis=0);scale=np.clip((sh-lo*0-sl)/np.maximum(hi-lo,.001),.4,2.);scale[2]=1
  for data in [target,closed]:
   select=data['cf_O_mayuge'][:,0]*side>0;data['cf_O_mayuge'][select]=(data['cf_O_mayuge'][select]-(lo+hi)/2)*scale+(sl+sh)/2
 evidence.update(control_points=len(controls),mouth_target=mouth_target.tolist(),warp_source=np.array(controls).tolist(),warp_target=np.array(desired).tolist())
 return target,closed,evidence

def fit_warp(problem,iterations=35,progress=None,initial=None):
 rig=problem.rig;target,closed_target,evidence=desired_shape(problem);n=rig.count;x=np.zeros(n) if initial is None else initial.copy();low=np.r_[np.full(52,-.5),np.full(n-52,-2.5)];high=np.r_[np.full(52,.5),np.full(n-52,3.)];penalty=np.r_[np.full(52,.00025),np.full(n-52,.00035)];trust=np.r_[np.full(52,.15),np.full(n-52,.4)]
 multipliers={'cf_O_face':20.,'cf_O_eyeline':3.,'cf_Ohitomi_L':4.,'cf_Ohitomi_R':4.,'cf_O_mayuge':1.,'cf_Ohitomi_L02':4.,'cf_Ohitomi_R02':4.};base=problem.base;weights={}
 for name,v in base.items():
  w=np.ones(len(v))*multipliers[name]/len(v)
  if name=='cf_O_face':
   mouth=(abs(v[:,0])<.03)&(v[:,1]>.0)&(v[:,1]<.025);w[mouth]*=3
  weights[name]=np.sqrt(w)[:,None]
 def system(x,jacobian=False):
  aa=[];bb=[];metrics={}
  for state,desired in [(False,target),(True,closed_target)]:
   response=rig.response(x,jacobian,state)
   for name,m in response.items():
    q=m['base']+m['delta']@x if jacobian else m['base'];error=q-desired[name];w=weights[name]*(.6 if state else 1);bb.append((-error*w).ravel())
    if jacobian:aa.append((m['delta']*w[:,:,None]).reshape(-1,n))
    metrics[('blink_' if state else '')+name]=float(np.sqrt(np.mean(np.sum(error**2,axis=1))))
  return np.vstack(aa) if jacobian else None,np.concatenate(bb),metrics
 _,b,before=system(x);cost=float(b@b+np.sum((x*penalty)**2));history=[]
 for it in range(iterations):
  start=time.monotonic();a,b,m=system(x,True);proposal=_bounded_quadratic(a,b+a@x,np.maximum(low,x-trust),np.minimum(high,x+trust),penalty,x);accepted=False
  for alpha in [1.,.5,.25,.125]:
   trial=x+alpha*(proposal-x);_,b,m=system(trial);newcost=float(b@b+np.sum((trial*penalty)**2))
   if newcost<cost:change=abs(trial-x).max();x=trial;cost=newcost;accepted=True;break
  h=dict(iteration=it,cost=cost,accepted=accepted,metrics=m,seconds=time.monotonic()-start);history.append(h)
  if progress:progress(x,h)
  if not accepted:trust*=.5
  if trust.max()<.02 or accepted and change<1e-5:break
 return dict(x=x,before=before,after=system(x)[2],history=history,warp=evidence,target={n:v.tolist() for n,v in target.items()},closed_target={n:v.tolist() for n,v in closed_target.items()})
