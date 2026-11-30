"""Measured KK native body response and explicit skinning; no source character data."""
from pathlib import Path
import numpy as np,collections
from core import read_json,write_json
from face_rig import Binary

def read_body(path):
 r=Binary(path)
 try:
  if r.integer()!=20261134:raise ValueError('Unexpected body dump format')
  n=r.integer();points=r.array(n*3).reshape(-1,3);tri=r.array(0);nt=r.integer();tri=np.frombuffer(r.f.read(nt*4),'<i4').reshape(-1,3).copy();vertices=r.array(n*3).reshape(-1,3);names=[];bind=[]
  for _ in range(r.integer()):names.append(r.string());bind.append(r.array(16).reshape(4,4))
  bw=np.frombuffer(r.f.read(n*32),dtype=np.dtype([('index','<i4',(4,)),('weight','<f4',(4,))])).copy()
  return dict(points=points,triangles=tri,vertices=vertices,bones=names,bind=np.array(bind),indices=bw['index'],weights=bw['weight'])
 finally:r.f.close()

def compile_calibration(directory):
 directory=Path(directory);base=read_json(directory/'base.json');counts=collections.Counter(b['name'] for b in base['bones']);excluded={n for n,c in counts.items() if c>1}
 while True:
  children={b['name'] for b in base['bones'] if b['parent'] in excluded};new=excluded|children
  if new==excluded:break
  excluded=new
 body=read_body(directory/'base.body')
 if set(body['bones'])&excluded:raise ValueError('Native body skin references ambiguous bone names')
 base['bones']=[b for b in base['bones'] if b['name'] not in excluded];names=[b['name'] for b in base['bones']]
 ids={n:i for i,n in enumerate(names)};parent=np.array([ids.get(b['parent'],-1) for b in base['bones']]);world=np.array([b['matrix'] for b in base['bones']]).reshape(-1,4,4)
 def local(data):
  by={b['name']:b for b in data['bones']};w=np.array([by[n]['matrix'] for n in names]).reshape(-1,4,4);return np.array([np.linalg.solve(w[j],w[i]) if j>=0 else w[i] for i,j in enumerate(parent)])
 origin=local(base);delta=[];shape=[];body=read_body(directory/'base.body')
 for i in range(len(base['body'])):
  endpoint=[];changes=[]
  for side in [0,1]:
   endpoint.append((local(read_json(directory/f'native-{i}-{side}.json'))-origin)/(-.25 if side==0 else .25));b=read_body(directory/f'native-{i}-{side}.body');assert b['vertices'].shape==body['vertices'].shape;changes.append((b['vertices']-body['vertices'])/(-.25 if side==0 else .25))
  delta.append(endpoint);shape.append(changes)
 np.savez_compressed(directory/'response.npz',names=np.array(names),parent=parent,origin=origin,delta=np.array(delta),shape=np.array(shape),vertices=body['vertices'],body_bones=np.array([ids[n] for n in body['bones']]),bind=body['bind'],indices=body['indices'],weights=body['weights'],triangles=body['triangles'],measured=body['points'])
 write_json(directory/'response.json',dict(schema=1,parameters=len(base['body']),neutral=base['body'],scope='Measured native KK body; source PMX values excluded',rows=base['bones']))
 return directory/'response.npz'

class BodyModel:
 def __init__(self,directory):
  self.directory=Path(directory);path=self.directory/'response.npz'
  if not path.is_file():compile_calibration(self.directory)
  self.data=np.load(path);self.names=self.data['names'].tolist();self.ids={n:i for i,n in enumerate(self.names)};self.parent=self.data['parent'];self.origin=self.data['origin'];self.delta=self.data['delta'];self.base_vertices=self.data['vertices'];self.shape=self.data['shape'];self.body_bones=self.data['body_bones'];self.bind=self.data['bind'];self.indices=self.data['indices'];self.weights=self.data['weights'];self.triangles=self.data['triangles'];self.rows={r['name']:r for r in read_json(self.directory/'response.json')['rows']};self.count=len(self.delta)
  order=[];seen=set()
  def visit(i):
   if i in seen:return
   if self.parent[i]>=0:visit(self.parent[i])
   seen.add(i);order.append(i)
  for i in range(len(self.names)):visit(i)
  self.order=order
 def local(self,parameters):
  x=np.asarray(parameters)-.5;response=self.delta[np.arange(self.count),(x>=0).astype(int)];return self.origin+np.einsum('i,ijkl->jkl',x,response)
 def pose(self,parameters,modifiers=None):
  local=self.local(parameters);modifiers=modifiers or {}
  for name,item in modifiers.items():
   i=self.ids[name];local[i,:3,:3]*=np.array(item.get('scale',[1,1,1]))[None,:];local[i,:3,3]=local[i,:3,3]*item.get('length',1)+np.array(item.get('position',[0,0,0]))
   # Verified KK/ABMX hand baseline behavior, active only on modified hands.
   if name in ['cf_j_hand_L','cf_j_hand_R']:local[i,:3,:3]*=np.array([1,.9,.9])[None,:]
  world=np.empty_like(local)
  for i in self.order:
   parent=self.parent[i];world[i]=world[parent]@local[i] if parent>=0 else local[i]
  return world
 def points(self,parameters,modifiers=None,indices=None):
  world=self.pose(parameters,modifiers);skin=world[self.body_bones]@self.bind;ii=self.indices if indices is None else self.indices[indices];ww=self.weights if indices is None else self.weights[indices];v=self.base_vertices if indices is None else self.base_vertices[indices]
  x=np.asarray(parameters)-.5;shape=self.shape[np.arange(self.count),(x>=0).astype(int)]
  if indices is not None:shape=shape[:,indices]
  v=v+np.einsum('i,ijk->jk',x,shape)
  return (np.einsum('nkij,nj->nki',skin[ii,:3,:3],v)+skin[ii,:3,3])*ww[:,:,None]
 def mesh(self,parameters,modifiers=None,indices=None):return self.points(parameters,modifiers,indices).sum(1)
 def snapshot(self,parameters,modifiers):
  world=self.pose(parameters,modifiers)
  return dict(predicted=True,body=list(parameters),bones=[dict(name=n,parent=self.rows[n]['parent'],matrix=world[i].ravel().tolist(),position=world[i,:3,3].tolist()) for i,n in enumerate(self.names)])
