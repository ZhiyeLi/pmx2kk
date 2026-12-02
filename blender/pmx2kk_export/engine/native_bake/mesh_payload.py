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
 return dict(vertices=v,binds=binds,triangles=tris,shapes=shapes)
def write(path,m):
 v=m['vertices'];f=io.BytesIO();f.write(struct.pack('<5i',0x35324D50,len(v),len(m['triangles']),len(m['binds']),len(m['shapes'])))
 f.write(v.astype(VERTEX).tobytes());f.write(np.asarray(m['binds'],dtype='<f4').transpose(0,2,1).tobytes())
 for t in m['triangles']:f.write(struct.pack('<i',len(t)));f.write(np.asarray(t,dtype='<i4').tobytes())
 for name,w,d in m['shapes']:
  raw=name.encode('utf8');n=len(raw)
  while n>=128:f.write(bytes([(n&127)|128]));n>>=7
  f.write(bytes([n]));f.write(raw);f.write(struct.pack('<f',w));f.write(np.asarray(d,dtype='<f4').tobytes())
 Path(path).write_bytes(f.getvalue())
def skin(m,worlds):
 v=m['vertices'];matrices=np.asarray(worlds)@m['binds']
 return np.sum(matrices[v['ids']]*v['weights'][:,:,None,None],axis=1)
def points(m,worlds):return np.einsum('nij,nj->ni',skin(m,worlds),np.c_[m['vertices']['v'][:,:3],np.ones(len(m['vertices']))])[:,:3]
