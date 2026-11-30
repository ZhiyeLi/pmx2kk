"""Complete missing native mouth endpoints from each PMX's measured vowel basis.

Authored semantics take priority. Native mouth residuals are transferred only to
vertices already participating in the source mouth, using position AND opening
direction to distinguish coincident upper/lower lips. Neutral geometry is intact.
"""
import numpy as np
from face_rig import Binary

VOWELS=('def_op','i_l_op','u_l_op','e_l_op','o_l_op','egao_op')
TONGUE={'pero_cl','name_op','name02_op'}
GENERIC={'あ','あ2','い','う','え','お','ん','一文字','m_normal_a','m_normal_i','m_normal_u','m_normal_e','m_normal_o','m_normal_n'}

def native_face(path):
 r=Binary(path)
 try:
  if r.integer()!=20261135:raise ValueError('Native expression calibration mismatch')
  for _ in range(r.integer()):
   name=r.string();nv,nt,ns=r.integer(),r.integer(),r.integer();v=r.array(nv*3).reshape(-1,3);r.array(nv*2);r.f.read(nt*4);d={}
   for i in range(ns):key=r.string().split('.')[-1][4:];d[key]=r.array(nv*3).reshape(-1,3)
   if name=='cf_O_face':return v,d
 finally:r.f.close()
 raise ValueError('Native face calibration absent')

def _fit(A,b):
 # Bounded least squares without an external SciPy dependency in Blender.
 h=A.T@A;g=A.T@b;ridge=max(float(np.trace(h))*1e-5,1e-15);h+=np.eye(len(h))*ridge
 step=1/max(float(np.linalg.eigvalsh(h)[-1]),1e-15);w=np.zeros(len(h))
 for _ in range(400):
  nxt=np.clip(w-step*(h@w-g),0,1.0)
  if nxt.sum()>1.0:nxt/=nxt.sum()
  if np.max(abs(nxt-w))<1e-7:break
  w=nxt
 return w

def _box(v):
 lo,hi=np.quantile(v,[.02,.98],axis=0);span=np.maximum(hi-lo,np.ptp(v,axis=0)*.05)
 span=np.maximum(span,span.max()*.05)
 return (lo+hi)*.5,span

def complete(vertices,deltas,parts,names,calibration):
 prefix='kuti_face.f00_';ids={n[len(prefix):]:i for i,n in enumerate(names) if n.startswith(prefix)}
 face=np.concatenate([np.full(p['vertices'],p['role']=='FACE') for p in parts]);mouth=[i for t,i in ids.items() if t not in TONGUE and t!='def_cl']
 original=deltas.copy();basis=[ids[t] for t in VOWELS];activity=np.linalg.norm(original[basis],axis=-1).max(0)
 region=face&(activity>max(float(activity.max())*.003,1e-8));src_ids=np.flatnonzero(region)
 if len(src_ids)<12:return dict(method='none',reason='Insufficient measured mouth deformation',synthesized=[])
 nv,nd=native_face(calibration);na=np.linalg.norm(np.array([nd[t] for t in VOWELS]),axis=-1).max(0);native_ids=np.flatnonzero(na>na.max()*.003)
 sc,ss=_box(vertices[src_ids]);nc,ns=_box(nv[native_ids]);scale=ss/ns
 sf=np.c_[(vertices[src_ids]-sc)/ss,original[ids['def_op'],src_ids,1]/ss[1]*2]
 nf=np.c_[(nv[native_ids]-nc)/ns,nd['def_op'][native_ids,1]/ns[1]*2]
 nearest=[];weights=[]
 for start in range(0,len(sf),256):
  dist=((sf[start:start+256,None]-nf[None])**2).sum(-1);ix=np.argsort(dist,axis=1)[:,:6];ds=np.take_along_axis(dist,ix,axis=1);w=1/np.maximum(ds,1e-5);w/=w.sum(1)[:,None];nearest.extend(native_ids[ix]);weights.extend(w)
 nearest=np.array(nearest);weights=np.array(weights);A=np.array([nd[t][native_ids].ravel() for t in VOWELS]).T
 evidence=[];face_parts=[p for p in parts if p['role']=='FACE']
 for token,i in ids.items():
  if token in TONGUE or token=='def_cl' or token in VOWELS or token[0:2] in ('a_','i_','u_','e_','o_'):continue
  semantics=[p['shape_semantics'][names[i]] for p in face_parts]
  chosen=[s.get('source') for s in semantics]
  # Replace an empty endpoint or a generic vowel fallback, never an authored
  # specific smile, frown, grin or other deliberately chosen PMX expression.
  if np.linalg.norm(original[i],axis=1).max()>1e-7 and any(x and x not in GENERIC for x in chosen):continue
  if np.linalg.norm(nd[token],axis=1).max()<1e-8:continue  # Native neutral endpoint: retain any authored closure.
  coeff=_fit(A,nd[token][native_ids].ravel());result=np.einsum('k,knj->nj',coeff,original[basis])
  residual=nd[token]-sum((nd[t]*w for t,w in zip(VOWELS,coeff)),np.zeros_like(nv));mapped=(residual[nearest]*weights[:,:,None]).sum(1)*scale
  # A convex vowel mix stays within authored oral excursions. Residuals also
  # use each vertex's measured movement budget, so nearly fixed upper lips
  # cannot be pushed as far as a freely opening lower jaw.
  limit=np.minimum(ss[0]*.12,activity[src_ids]*.25);length=np.linalg.norm(mapped,axis=1);mapped*=np.minimum(1,limit/np.maximum(length,1e-12))[:,None]
  fade=np.minimum(1,activity[src_ids]/max(float(np.quantile(activity[src_ids],.4)),1e-12));result[src_ids]+=mapped*fade[:,None]
  total=np.linalg.norm(result,axis=1);cap=max(ss[0]*.6,float(np.linalg.norm(original[basis],axis=-1).max())*1.2)
  if not np.isfinite(result).all() or total.max()>cap:
   evidence.append(dict(channel=names[i],status='rejected',reason='Mouth deformation exceeds measured width bound'));continue
  deltas[i]=result
  evidence.append(dict(channel=names[i],status='estimated',prior_sources=chosen,coefficients=coeff.tolist(),maximum_delta=float(total.max()),residual_maximum=float(np.linalg.norm(mapped,axis=1).max())))
 return dict(method='convex source vowel mixture plus locally bounded lip residual transfer',synthesized=evidence,source_mouth_vertices=len(src_ids),source_mouth_center=sc.tolist(),source_mouth_span=ss.tolist(),manual_review='Estimated expressions need front/side review; existing teeth/tongue geometry is required for visible oral detail')
