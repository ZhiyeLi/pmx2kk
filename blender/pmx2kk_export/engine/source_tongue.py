"""Transfer calibrated native tongue motion onto an explicitly identified source tongue.

The source mesh, UV and neutral geometry remain intact. Ambiguous merged mouth
parts are left unsupported rather than guessing a tongue region.
"""
import numpy as np,re
from face_rig import Binary


def read_native(path):
 r=Binary(path);meshes={}
 try:
  if r.integer()!=20261135:raise ValueError('Unexpected native mouth calibration')
  for _ in range(r.integer()):
   name=r.string();n=r.integer();nt=r.integer();ns=r.integer();v=r.array(n*3).reshape(-1,3);uv=r.array(n*2);tri=r.f.read(nt*4);shapes={}
   for i in range(ns):key=r.string().split('.')[-1][4:];shapes[key]=r.array(n*3).reshape(-1,3)
   meshes[name]=dict(vertices=v,shapes=shapes)
 finally:r.f.close()
 return meshes['o_tang']


def transfer(vertices,deltas,evidence,materials,names,calibration):
 channels=[names.index('kuti_face.f00_'+n) for n in ['pero_cl','name_op','name02_op']];missing=[i for i in channels if np.linalg.norm(deltas[i],axis=1).max()<1e-5]
 if not missing:return dict(method='authored PMX tongue actions',synthesized=[])
 offset=0;regions=[];face_region=[]
 for part in evidence:
  name=materials[part['id']]['name'];count=part['vertices']
  if re.search(r'舌|tongue|sita|tang',name,re.I) and not re.search(r'口腔|mouth|tooth|teeth|歯|牙',name,re.I):regions.extend(range(offset,offset+count))
  if part.get('role')=='FACE':face_region.extend(range(offset,offset+count))
  offset+=count
 if not regions:return dict(method='none',unsupported=[names[i] for i in missing],reason='No authored tongue action or unambiguous standalone tongue material; add a source tongue morph')
 source=vertices[regions];native=read_native(calibration);v=native['vertices'];lo=v.min(0);span=np.ptp(v,axis=0);source_span=np.ptp(source,axis=0)
 if np.any(source_span<1e-5):return dict(method='none',unsupported=[names[i] for i in missing],reason='Degenerate source tongue geometry')
 scale=source_span/span;normalized=(source-source.min(0))/source_span;reference=(v-lo)/span;distance=np.sum((normalized[:,None]-reference[None])**2,axis=-1);nearest=np.argsort(distance,axis=1)[:,:6];d2=np.take_along_axis(distance,nearest,axis=1);weight=1/np.maximum(d2,1e-6);weight/=weight.sum(1)[:,None];a=names.index('kuti_face.f00_def_op');opening=.8;result=[]
 for i in missing:
  token=names[i].split('.')[-1][4:];native_extra=native['shapes'][token]-opening*native['shapes']['def_op'];motion=(native_extra[nearest]*weight[:,:,None]).sum(1)*scale;deltas[i]=deltas[a]*opening;deltas[i,regions]+=motion
  correction=0.
  if face_region:
   surface=(vertices+deltas[i])[face_region];center=source.mean(0);near=(abs(surface[:,0]-center[0])<source_span[0]*.7)&(abs(surface[:,1]-center[1])<source_span[1]*2)&(surface[:,2]>source[:,2].max()-source_span[0]*.2)
   if np.count_nonzero(near)>=5:
    lip_front=float(np.quantile(surface[near,2],.75));tip_front=float(np.max((vertices+deltas[i])[regions,2]));correction=max(0.,lip_front+source_span[0]*.12-tip_front)
    deltas[i,regions,2]+=correction*normalized[:,2]**2
  result.append(dict(channel=names[i],maximum_transfer=float(np.linalg.norm(motion,axis=1).max()),lip_clearance_extension=correction))
 return dict(method='native tongue endpoint transfer in measured source tongue bounding coordinates; source A mouth for jaw opening',synthesized=result,source_vertices=len(regions),source_dimensions=source_span.tolist(),scale=scale.tolist(),manual_review='Check tongue tip against lips in front and side views; this is an estimated action, not authored source motion')
