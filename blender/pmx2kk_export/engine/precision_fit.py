"""Experimental semantic surface/contour solve with expanded ABMX control space."""
import numpy as np,time
from precision_features import extract,polar_map,triangle_samples,mapped,closest,eye_contour,eye_contour_delta
from eye_features import source_cloud,native_cloud_map,read_uv
from facefit import aperture_curve,_bounded_quadratic
from eye_refine import front_surface

class ShapeProblem:
 def __init__(self,target,rig,uv_directory,weights=None):
  self.rig=rig;self.target=target;self.f=extract(target);self.weights=dict(surface=8.,rim=10.,mouth=12.,iris=3.,brow=1.,lash=.5,blink=25.)
  if weights:self.weights.update(weights)
  self.base=rig.pose(np.zeros(rig.count));v=self.base['cf_O_face'];tri=rig.models['cf_O_face']['triangles'];self.maps={};self.sources={};self.weights_changed=weights
  def region(q):
   # Eye openings and the lip crease have explicit semantic terms below.
   eye=(abs(q[:,0])>.023)&(abs(q[:,0])<.095)&(q[:,1]>.047)&(q[:,1]<.107)
   lip=(abs(q[:,0])<.032)&(q[:,1]>-.002)&(q[:,1]<.025)
   return (q[:,1]>-.029)&(q[:,1]<.14)&(q[:,2]>.025)&(~eye)
  self.native_tri=tri[region(v[tri].mean(1))];self.source_tri=self.f['triangles'][region(self.f['face'][self.f['triangles']].mean(1))]
  for attr,points in [('native_tri',v),('source_tri',self.f['face'])]:
   selected=getattr(self,attr);centers=points[selected].mean(1);_,_,_,z,covered=front_surface(points,selected,centers[:,:2]);keep=covered&(centers[:,2]>=z-.0003);setattr(self,attr,selected[keep])
  ids,bary=triangle_samples(v,self.native_tri,850);self.maps['surface']=(ids,bary)
  ids,bary=triangle_samples(self.f['face'],self.source_tri,850);self.sources['surface']=mapped(self.f['face'],ids,bary)
  for side in ['L','R']:
   cloud=source_cloud(self.f['features']['iris']);cloud=cloud[cloud[:,0]*(-1 if side=='L' else 1)>0];center=(cloud[:,:2].min(0)+cloud[:,:2].max(0))/2
   self.maps['center_'+side]=center
   whites=self.f['features']['sclera'];wv=[];wt=[];offset=0
   for row in whites:
    tt=row['triangles'];take=(row['vertices'][tt][:,:,0].mean(1)*(-1 if side=='L' else 1)>0);wv.append(row['vertices']);wt.append(tt[take]+offset);offset+=len(row['vertices'])
   wv=np.concatenate(wv);wt=np.concatenate(wt)
   contour=eye_contour(self.f['face'],self.f['triangles'],wv,wt,center)
   self.sources['rim_'+side]=contour['points']
   name='cf_Ohitomi_'+side+'02';uv=read_uv(str(uv_directory)+'/actual.bin.'+name+'.uv');near=np.argsort(np.sum((uv-.5)**2,axis=1))[:8];self.maps['iris_'+side]=(near[:,None],np.ones((len(near),1))/len(near));cloud=source_cloud(self.f['features']['iris']);cloud=cloud[cloud[:,0]*(-1 if side=='L' else 1)>0];self.sources['iris_'+side]=((cloud.min(0)+cloud.max(0))/2)[None];self.sources['iris_cloud_'+side]=cloud
  for kind,name in [('brow','cf_O_mayuge'),('lash','cf_O_eyeline')]:
   source=source_cloud(self.f['features'][kind]);self.sources[kind]=source[np.linspace(0,len(source)-1,min(240,len(source)),dtype=int)];m=native_cloud_map(rig,uv_directory,name);self.maps[kind]=(m['tri'],m['bary'])
  # Identify the neutral native lip crease by the front-surface depth trough.
  xs=np.linspace(-.0185,.0185,25);ys=np.linspace(.004,.015,41);xx,yy=np.meshgrid(xs,ys,indexing='ij');xy=np.column_stack([xx.ravel(),yy.ravel()]);ids,bary,_,z,valid=front_surface(v,tri,xy);zz=z.reshape(len(xs),len(ys));curvature=zz[:,1:-1]-(zz[:,:-2]+zz[:,2:])*.5;curvature=np.where(np.isfinite(curvature),curvature,np.inf);choice=np.argmin(curvature+abs(ys[None,1:-1]-.010)*.005,axis=1)+1;selected=np.arange(len(xs))*len(ys)+choice
  self.maps['mouth']=(ids[selected],bary[selected]);self.sources['mouth']=self.f['mouth'];self.last={}
 def terms(self,posed,closed):
  result=[];v=posed['cf_O_face'];tri=self.rig.models['cf_O_face']['triangles']
  def add(name,mesh,ids,bary,desired,w,axes=(1,1,1)):
   result.append(dict(name=name,mesh=mesh,ids=ids,bary=bary,target=desired,weight=w,axes=np.array(axes)))
  ids,bary=self.maps['surface'];q=mapped(v,ids,bary);si,sb=closest(q,self.f['face'],self.source_tri);desired=mapped(self.f['face'],si,sb);add('surface_native','cf_O_face',ids,bary,desired,self.weights['surface'])
  source=self.sources['surface'];ni,nb=closest(source,v,self.native_tri);add('surface_source','cf_O_face',ni,nb,source,self.weights['surface'])
  for side in ['L','R']:
   name='cf_Ohitomi_'+side;contour=eye_contour(v,tri,posed[name],self.rig.models[name]['triangles'],self.maps['center_'+side]);result.append(dict(name='rim_'+side,mesh='cf_O_face',contour=contour,ids=contour['face_ids'],bary=contour['face_bary'],target=self.sources['rim_'+side],weight=self.weights['rim'],axes=np.array([1,1,.8]),white_name=name))
   ids,bary=self.maps['iris_'+side];add('iris_'+side,'cf_Ohitomi_'+side+'02',ids.T,bary.T,self.sources['iris_'+side],self.weights['iris'],(1,1,0))
  ids,bary=self.maps['mouth'];add('mouth','cf_O_face',ids,bary,self.sources['mouth'],self.weights['mouth'],(1,1,.15))
  for kind,name in [('brow','cf_O_mayuge'),('lash','cf_O_eyeline')]:
   ids,bary=self.maps[kind];q=mapped(posed[name],ids,bary);source=self.sources[kind]
   for sign in [-1,1]:
    src=source[source[:,0]*sign>0];ix=np.where(q[:,0]*sign>0)[0]
    if len(src)<5 or len(ix)<5:continue
    distance=np.sum(((q[ix,None]-src[None])*[1,1,.5])**2,axis=2);nearest=distance.argmin(1);add(kind+str(sign),name,ids[ix],bary[ix],src[nearest],self.weights[kind],(1,1,.5))
  # Iris lies above a solid native sclera. PMX may use a sclera with a central hole;
  # their raw depth coordinates are not interchangeable.
  for side in ['L','R']:
   name='cf_Ohitomi_'+side+'02';white_name='cf_Ohitomi_'+side;source=self.sources['iris_cloud_'+side];source=source[np.linspace(0,len(source)-1,100,dtype=int)]
   ii,ib,inn,iz,ic=front_surface(posed[name],self.rig.models[name]['triangles'],source[:,:2]);wi,wb,wn,wz,wc=front_surface(posed[white_name],self.rig.models[white_name]['triangles'],source[:,:2]);valid=ic&wc
   if valid.any():result.append(dict(name='iris_depth_'+side,mesh=name,ids=ii[valid],bary=ib[valid],target=None,weight=12.,axes=np.ones(1),relative=True,other_mesh=white_name,other_ids=wi[valid],other_bary=wb[valid],normal=wn[valid],own_normal=inn[valid],margin=.0005))
   cp=mapped(closed[name],ii[ic],ib[ic]);fi,fb,fn,fz,fc=front_surface(closed['cf_O_face'],tri,cp[:,:2]);take=fc
   if self.weights['blink']>0 and take.any():result.append(dict(name='blink_'+side,mesh=name,ids=ii[ic][take],bary=ib[ic][take],target=None,weight=self.weights['blink'],axes=np.ones(1),closed=True,relative=True,hinge=True,normalizer=100,other_mesh='cf_O_face',other_ids=fi[take],other_bary=fb[take],normal=fn[take],margin=-.0002))
  return result
 def system(self,x,jacobian=False):
  posed=self.rig.pose(x);closed=self.rig.pose(x,True);terms=self.terms(posed,closed);aa=[];bb=[];metrics={}
  response=self.rig.response(x,True) if jacobian else None
  rim_derivatives={}
  if jacobian and getattr(self,'exact_rim',False):
   rim_terms=[t for t in terms if t.get('contour')]
   for term in rim_terms:
    data=term['contour'];name=term['white_name'];deriv=np.zeros((48,3,self.rig.count));fids=np.unique(data['face_ids']);wids=np.unique(data['white_ids']);affected=np.where(np.maximum(np.max(abs(response['cf_O_face']['delta'][fids]),axis=(0,1)),np.max(abs(response[name]['delta'][wids]),axis=(0,1)))>1e-8)[0]
    for i in affected:
     trial=x.copy();trial[i]+=.001;pp=self.rig.pose(trial);dd=eye_contour(pp['cf_O_face'],self.rig.models['cf_O_face']['triangles'],pp[name],self.rig.models[name]['triangles'],self.maps['center_'+term['name'][-1]])
     deriv[:,:,i]=(dd['points']-data['points'])/.001
    rim_derivatives[term['name']]=deriv
  response_closed=self.rig.response(x,True,True) if jacobian and any(t.get('closed') for t in terms) else None
  for term in terms:
   name=term['mesh'];ids,bary=term['ids'],term['bary'];q=mapped((closed if term.get('closed') else posed)[name],ids,bary)
   if term.get('relative'):
    pp=closed if term.get('closed') else posed;rr=response_closed if term.get('closed') else response;fq=mapped(pp[term['other_mesh']],term['other_ids'],term['other_bary']);error=np.sum((q-fq)*term['normal'],axis=1)[:,None]-term['margin'];axes=np.ones(1)
    if jacobian:
     d=np.sum(rr[name]['delta'][ids]*bary[:,:,None,None],axis=1);fd=np.sum(rr[term['other_mesh']]['delta'][term['other_ids']]*term['other_bary'][:,:,None,None],axis=1);d=(np.einsum('ncp,nc->np',d,term.get('own_normal',term['normal']))-np.einsum('ncp,nc->np',fd,term['normal']))[:,None,:]
   else:
    axes=term['axes'];error=(q-term['target'])*axes
    if jacobian:d=np.sum(response[name]['delta'][ids]*bary[:,:,None,None],axis=1)*axes[None,:,None]
   if term.get('contour'):
    error=(term['contour']['points']-term['target'])*axes
    if jacobian:
     wr=dict(response[term['white_name']],x=x);d=(rim_derivatives[term['name']] if term['name'] in rim_derivatives else eye_contour_delta(term['contour'],response['cf_O_face'],wr))*axes[None,:,None]
   if term.get('hinge'):
    active=error>0
    if jacobian:d*=active[:,:,None]
    error=np.maximum(error,0)
   metrics[term['name']]=float(np.sqrt(np.mean(np.sum(error**2,axis=1))))
   factor=np.sqrt(term['weight']/term.get('normalizer',len(q)));bb.append((-error*factor).ravel())
   if jacobian:aa.append((d*factor).reshape(-1,self.rig.count))
  return np.vstack(aa) if jacobian else None,np.concatenate(bb),metrics
 def solve(self,initial,iterations=35,active=None,progress=None):
  x=initial.copy();origin=x.copy();n=len(x);active=np.arange(n) if active is None else np.array(active)
  low=np.r_[np.full(52,-.5),np.full(n-52,-2.5)];high=np.r_[np.full(52,.5),np.full(n-52,3.)]
  penalty=np.r_[np.full(52,.00035),np.full(n-52,.00045)];trust=np.r_[np.full(52,.13),np.full(n-52,.35)]
  def score(q):
   _,b,m=self.system(q);return float(b@b+np.sum((q*penalty)**2)),m
  cost,before=score(x);history=[]
  for it in range(iterations):
   start=time.monotonic();a,b,m=self.system(x,True);ar=a[:,active];pr=penalty[active];rhs=b+a@x;rhs-=a[:,np.setdiff1d(np.arange(n),active)]@x[np.setdiff1d(np.arange(n),active)]
   proposed=_bounded_quadratic(ar,rhs,np.maximum(low[active],x[active]-trust[active]),np.minimum(high[active],x[active]+trust[active]),pr,x[active]);accepted=False
   for step in [1.,.5,.25,.125,.0625]:
    trial=x.copy();trial[active]+=step*(proposed-x[active])
    try:newcost,mm=score(trial)
    except ValueError:continue
    if newcost<cost:change=float(abs(trial-x).max());x=trial;cost=newcost;m=mm;accepted=True;break
   h=dict(iteration=it,cost=cost,accepted=accepted,metrics=m,seconds=time.monotonic()-start);history.append(h)
   if progress:progress(x,h)
   if not accepted:
    trust*=.5
    if trust.max()<.02:break
   elif change<1e-5:break
  return dict(x=x,before=before,after=score(x)[1],history=history)
