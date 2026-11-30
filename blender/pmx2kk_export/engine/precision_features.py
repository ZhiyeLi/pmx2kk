"""Geometric features for facial fitting; independent of character names."""
import numpy as np
from facefit import triangles,boundary_components,aperture_curve
from eye_features import components,source_features,source_cloud,pixels,sample,bary_samples

def row_for(m,ids,dark=False):
 allowed=set(ids);tt=[];uv=[]
 for poly,p in zip(m['polygons'],m['polygon_uvs']):
  if poly[0] not in allowed:continue
  for i in range(1,len(poly)-1):tt.append([poly[0],poly[i],poly[i+1]]);uv.append([p[0],p[i],p[i+1]])
 return dict(vertices=np.array(m['vertices']),triangles=np.array(tt),uv=np.array(uv),texture=m['texture'],dark=dark)

def extract(target):
 if any('polygon_uvs' not in m or not m.get('texture') for m in target.get('meshes',[])):
  raise ValueError('Facial measurements lack per-polygon UV/texture data; rebuild measurements from the current PMX instead of reusing a 0.3.0 target')
 features=source_features(target);face=next(m for m in target['meshes'] if m['role']=='FACE');v=np.array(face['vertices']);tri=triangles(face['polygons']);skin=np.array(face['skin_indices']);tri=tri[np.isin(tri[:,0],skin)];ip=source_cloud(features['iris']);eye=(ip.min(0)+ip.max(0))/2;span=np.ptp(ip[:,0]);evidence={}
 # Material-merged PMX heads: classify detached geometry by anatomy AND sampled texture.
 missing=[k for k in ['sclera','brow','lash'] if not features[k]]
 for ids in components(face):
  q=v[ids];center=q.mean(0);extent=np.ptp(q,axis=0)
  if len(ids)<8 or abs(center[0]-eye[0])<span*.10 or extent[0]>span*.75:continue
  row=row_for(face,ids);rgb=sample(pixels(row['texture']),row['uv'].mean(1));color=np.median(rgb[rgb[:,3]>.5],axis=0)
  if not np.isfinite(color).all():continue
  kind=None
  if center[1]>eye[1]+.035 and extent[1]<.025 and center[2]>.05:kind='brow'
  elif abs(center[1]-eye[1])<.03 and extent[1]<.07 and center[2]>.05:
   if color[:3].min()>.8 and np.ptp(color[:3])<.12:kind='sclera'
   elif color[:3].max()<.7:kind='lash'
  if kind in missing:features[kind].append(row);evidence[kind]='connected component + position + source texture color'
 # Mouth: explicit thin boundary; otherwise a frontal lip component with dark UV ink.
 expected=eye[1]-.065;loops=boundary_components(v,face['polygons']);candidates=[ix for ix in loops if abs(v[ix,0].mean()-eye[0])<.012 and abs(v[ix,1].mean()-expected)<.023 and np.ptp(v[ix,0])>.012 and np.ptp(v[ix,1])<.005 and v[ix,2].mean()>.06]
 if candidates:
  ix=min(candidates,key=lambda ix:abs(v[ix,1].mean()-expected));mouth=v[ix];evidence['mouth']='thin skin opening boundary'
 else:
  candidates=[]
  for ids in components(face):
   q=v[ids];extent=np.ptp(q,axis=0)
   if abs(q[:,0].mean()-eye[0])<.01 and abs(q[:,1].mean()-expected)<.02 and .015<extent[0]<.08 and extent[1]<.02 and q[:,2].mean()>.08:
    cloud=source_cloud([row_for(face,ids,True)])
    if len(cloud)>8:candidates.append((cloud,ids))
  if not candidates:raise ValueError('Mouth landmark missing; do not silently fit without it')
  mouth,ids=max(candidates,key=lambda q:q[0][:,2].mean());tri=np.concatenate([tri,row_for(face,ids)['triangles']]);evidence['mouth']='frontal connected lip component / UV dark ink'
 mouth=mouth[mouth[:,2]>np.quantile(mouth[:,2],.1)];lo,hi=np.quantile(mouth[:,0],[.005,.995]);mouth_curve=[]
 for t in np.linspace(0,1,25):
  x=lo+(hi-lo)*t;near=np.argsort(abs(mouth[:,0]-x))[:max(2,len(mouth)//30)];mouth_curve.append([x,np.median(mouth[near,1]),np.max(mouth[near,2])])
 rings={}
 for sign,label in [(-1,'L'),(1,'R')]:
  iris=ip[ip[:,0]*sign>0];ec=(iris.min(0)+iris.max(0))/2
  eligible=[ix for ix in loops if len(ix)>=8 and v[ix,0].mean()*sign>0 and abs(v[ix,1].mean()-ec[1])<.025 and np.ptp(v[ix,0])>.025 and np.ptp(v[ix,1])>.01]
  if eligible:ring=v[min(eligible,key=lambda ix:np.linalg.norm(v[ix].mean(0)-ec))];evidence['eye_'+label]='skin opening boundary'
  else:
   white=source_cloud(features['sclera']);white=white[white[:,0]*sign>0]
   if len(white)<10:raise ValueError('Missing sclera for skin/eye intersection')
   ring=aperture_curve(v,tri,white)[3];evidence['eye_'+label]='outer facial skin / separately identified sclera intersection'
  if len(ring)<10:raise ValueError('Eye contour unreliable')
  rings[label]=ring
 return dict(face=v,triangles=tri,features=features,mouth=np.array(mouth_curve),rings=rings,eye=eye,evidence=evidence)

def polar_map(points,count=48):
 c=(points[:,:2].min(0)+points[:,:2].max(0))/2;a=np.arctan2(points[:,1]-c[1],points[:,0]-c[0]);order=np.argsort(a);a=a[order];angle=np.linspace(-np.pi,np.pi,count,endpoint=False)
 ext=np.r_[a[-1]-2*np.pi,a,a[0]+2*np.pi];ids=np.r_[order[-1],order,order[0]];ix=np.searchsorted(ext,angle)-1;t=(angle-ext[ix])/np.maximum(ext[ix+1]-ext[ix],1e-10)
 return np.column_stack([ids[ix],ids[ix+1]]),np.column_stack([1-t,t])

def triangle_samples(v,tri,count=1000):
 rng=np.random.default_rng(29032);area=np.linalg.norm(np.cross(v[tri[:,1]]-v[tri[:,0]],v[tri[:,2]]-v[tri[:,0]]),axis=1);idx=rng.choice(len(tri),count,p=area/area.sum());uv=rng.random((count,2));over=uv.sum(1)>1;uv[over]=1-uv[over];return tri[idx],np.column_stack([1-uv.sum(1),uv])

def mapped(v,ids,bary):return np.sum(v[ids]*bary[:,:,None],axis=1)

def closest(q,v,tri,k=12):
 vv=v[tri];center=vv.mean(1);out=[];weights=[]
 for block in np.array_split(q,max(1,int(np.ceil(len(q)/80)))):
  ids=np.argpartition(np.sum((block[:,None]-center[None])**2,axis=2),min(k,len(tri)-1),axis=1)[:,:k];t=vv[ids];d=block[:,None]-t[:,:,0];a=t[:,:,1]-t[:,:,0];b=t[:,:,2]-t[:,:,0];aa=(a*a).sum(2);ab=(a*b).sum(2);bb=(b*b).sum(2);ad=(a*d).sum(2);bd=(b*d).sum(2);det=aa*bb-ab*ab;u=(bb*ad-ab*bd)/np.maximum(det,1e-20);w=(aa*bd-ab*ad)/np.maximum(det,1e-20);bary=np.stack([1-u-w,u,w],axis=2)
  candidates=[np.where((bary.min(2)>=0)[:,:,None],bary,np.nan)]
  for i,j in [(0,1),(1,2),(2,0)]:
   edge=t[:,:,j]-t[:,:,i];alpha=np.clip(np.sum((block[:,None]-t[:,:,i])*edge,axis=2)/np.maximum(np.sum(edge*edge,axis=2),1e-20),0,1);bw=np.zeros_like(bary);bw[:,:,i]=1-alpha;bw[:,:,j]=alpha;candidates.append(bw)
  bw=np.stack(candidates,axis=2);pos=np.sum(t[:,:,None]*bw[:,:,:,:,None],axis=3);dist=np.sum((pos-block[:,None,None])**2,axis=3);dist=np.where(np.isfinite(dist),dist,np.inf);choice=dist.reshape(len(block),-1).argmin(1);aidx=choice//4;bidx=choice%4;rows=np.arange(len(block));out.append(tri[ids[rows,aidx]]);weights.append(bw[rows,aidx,bidx])
 return np.concatenate(out),np.concatenate(weights)

def eye_contour(face,face_tri,white,white_tri,center,count=48):
 from eye_refine import front_surface
 angle=np.linspace(-np.pi,np.pi,count,endpoint=False);direction=np.column_stack([np.cos(angle),np.sin(angle)])
 used=white[np.unique(white_tri)];lo=used[:,:2].min(0)-.002;hi=used[:,:2].max(0)+.002;fv=face[face_tri];candidate=np.all(fv[:,:,:2].max(1)>=lo,axis=1)&np.all(fv[:,:,:2].min(1)<=hi,axis=1);ft=face_tri[candidate]
 radius=float(np.max(np.linalg.norm(used[:,:2]-center,axis=1)))*1.05
 def surfaces(xy):
  a=front_surface(face,ft,xy);b=front_surface(white,white_tri,xy);visible=b[-1]&((~a[-1])|(b[-2]>=a[-2]));return a,b,visible
 radii=np.linspace(0,radius,25);xy=center+direction[:,None]*radii[None,:,None];a,b,visible=surfaces(xy.reshape(-1,2));visible=visible.reshape(count,-1)
 if not np.all(visible.any(1)):raise ValueError('Eye center outside visible opening')
 last=np.max(np.where(visible,np.arange(len(radii)),0),axis=1);low=radii[last];high=radii[np.minimum(last+1,len(radii)-1)]
 for _ in range(16):
  middle=(low+high)*.5;a,b,valid=surfaces(center+direction*middle[:,None]);low=np.where(valid,middle,low);high=np.where(valid,high,middle)
 xy=center+direction*low[:,None];a,b,valid=surfaces(xy);points=np.column_stack([xy,b[-2]])
 return dict(points=points,face_ids=a[0],face_bary=a[1],face_normal=a[2],white_ids=b[0],white_bary=b[1],white_normal=b[2],direction=direction,intersection=a[-1]&(abs(a[-2]-b[-2])<.0002))

def eye_contour_delta(data,face_response,white_response):
 f=np.sum(face_response['delta'][data['face_ids']]*data['face_bary'][:,:,None,None],axis=1);w=np.sum(white_response['delta'][data['white_ids']]*data['white_bary'][:,:,None,None],axis=1)
 df=np.einsum('ncp,nc->np',f,data['face_normal']);dw=np.einsum('ncp,nc->np',w,data['white_normal']);u=data['direction'];grad_f=-data['face_normal'][:,:2];grad_w=-data['white_normal'][:,:2];den=np.sum((grad_f-grad_w)*u,axis=1);den=np.where(abs(den)>.03,den,np.where(den>=0,.03,-.03));dr=-(df-dw)/den[:,None];dz=dw+np.sum(grad_w*u,axis=1)[:,None]*dr
 out=np.concatenate([u[:,:,None]*dr[:,None,:],dz[:,None,:]],axis=1)
 # A rim can lie on the outer border of the white mesh rather than at a skin intersection.
 outer=~data['intersection']
 if outer.any():
  ids=data['white_ids'][outer];bary=data['white_bary'][outer];vertices=white_response['base']+white_response['delta']@white_response['x'];opposite=bary.argmin(1);rows=np.arange(len(ids));ia=ids[rows,(opposite+1)%3];ib=ids[rows,(opposite+2)%3];edge=vertices[ib]-vertices[ia];normal=np.column_stack([-edge[:,1],edge[:,0]]);dot=np.sum(normal*u[outer],axis=1);dot=np.where(abs(dot)>1e-8,dot,1e-8);dr=np.einsum('ncp,nc->np',w[outer,:2],normal)/dot[:,None];ds=np.einsum('ncp,nc->np',u[outer,:,None]*dr[:,None,:]-w[outer,:2],edge[:,:2])/np.maximum(np.sum(edge[:,:2]**2,axis=1),1e-12)[:,None];out[outer,:2]=u[outer,:,None]*dr[:,None,:];out[outer,2]=w[outer,2]+edge[:,2,None]*ds
 return out
