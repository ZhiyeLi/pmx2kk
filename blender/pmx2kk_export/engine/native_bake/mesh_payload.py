import io,struct
from pathlib import Path
import numpy as np
VERTEX=np.dtype([('v','<f4',(8,)),('ids','<i4',(4,)),('weights','<f4',(4,))])
def read(path):
 f=io.BytesIO(Path(path).read_bytes());magic,nv,ns,nb,nsh=struct.unpack('<5i',f.read(20));assert magic==0x35324D50
 v=np.frombuffer(f.read(nv*64),dtype=VERTEX).copy()
 binds=np.frombuffer(f.read(nb*64),dtype='<f4').reshape(nb,4,4).transpose(0,2,1).copy()
 tris=[np.frombuffer(f.read(struct.unpack('<i',f.read(4))[0]*4),dtype='<i4').copy() for _ in range(ns)]
 shapes=[]
 for _ in range(nsh):
  size=0;shift=0
  while True:
   b=f.read(1)[0];size|=(b&127)<<shift;shift+=7
   if b<128:break
  name=f.read(size).decode('utf8');weight=struct.unpack('<f',f.read(4))[0]
  shapes.append((name,weight,np.frombuffer(f.read(nv*12),dtype='<f4').reshape(nv,3).copy()))
 assert f.tell()==len(f.getvalue())
 result=dict(vertices=v,binds=binds,triangles=tris,shapes=shapes)
 aux=Path(str(path)+'.aux')
 if aux.is_file():
  from .body_attributes import read as read_aux
  result['aux']=read_aux(aux,nv)
 frames=Path(str(path)+'.frames.npz')
 if frames.is_file():
  with np.load(frames) as f:
   result['frames']={name:[(float(w),d.copy()) for w,d in zip(f['weights_'+str(i)],f['deltas_'+str(i)])] for i,(name,_,_) in enumerate(shapes) if 'weights_'+str(i) in f}
 observed=Path(str(path)+'.frames')
 if observed.is_file():
  f=io.BytesIO(observed.read_bytes());count,ns=struct.unpack('<2i',f.read(8))
  if count!=nv:raise ValueError('Progressive capture vertex count changed')
  result['frames']={}
  for _ in range(ns):
   index,nf=struct.unpack('<2i',f.read(8));rows=[]
   for _ in range(nf):
    weight=struct.unpack('<f',f.read(4))[0];delta=np.frombuffer(f.read(nv*12),dtype='<f4').reshape(nv,3).copy();rows.append((weight,delta))
   result['frames'][shapes[index][0]]=rows
  if f.tell()!=len(f.getvalue()):raise ValueError('Unexpected progressive capture data')
 return result
def write(path,m):
 v=m['vertices'];f=io.BytesIO();f.write(struct.pack('<5i',0x35324D50,len(v),len(m['triangles']),len(m['binds']),len(m['shapes'])))
 f.write(v.astype(VERTEX).tobytes());f.write(np.asarray(m['binds'],dtype='<f4').transpose(0,2,1).tobytes())
 for t in m['triangles']:f.write(struct.pack('<i',len(t)));f.write(np.asarray(t,dtype='<i4').tobytes())
 for name,w,d in m['shapes']:
  raw=name.encode('utf8');n=len(raw)
  while n>=128:f.write(bytes([(n&127)|128]));n>>=7
  f.write(bytes([n]));f.write(raw);f.write(struct.pack('<f',w));f.write(np.asarray(d,dtype='<f4').tobytes())
 Path(path).write_bytes(f.getvalue())
 if 'aux' in m:
  from .body_attributes import write as write_aux
  write_aux(str(path)+'.aux',m['aux'],len(v))
 if 'frames' in m:
  arrays={}
  for i,(name,_,_) in enumerate(m['shapes']):
   if name in m['frames']:
    arrays['weights_'+str(i)]=[w for w,d in m['frames'][name]]
    arrays['deltas_'+str(i)]=np.asarray([d for w,d in m['frames'][name]],dtype='<f4')
  np.savez_compressed(str(path)+'.frames.npz',**arrays)
def skin(m,worlds):
 v=m['vertices'];matrices=np.asarray(worlds)@m['binds']
 return np.sum(matrices[v['ids']]*v['weights'][:,:,None,None],axis=1)
def points(m,worlds):return np.einsum('nij,nj->ni',skin(m,worlds),np.c_[m['vertices']['v'][:,:3],np.ones(len(m['vertices']))])[:,:3]
