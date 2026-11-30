"""Retain authored head/neck skinning in the source face, without changing the body."""
import numpy as np
from mathutils import Vector
U=np.array([[-1.,0,0],[0,0,1.],[0,-1.,0]])
PREFIX='PMX2KK_BODY_'

class Skin:
    def __init__(self,head,report):
        self.shell=head.get('source_shell')
        if self.shell is None:raise ValueError('原 PMX 保形需要 AUTO 身体求解，以保留头颈蒙皮')
        self.source={b['name']:b for b in report['bones']}
        self.anchor=np.array(self.shell.runtime['cf_s_head']);self.inverse=np.linalg.inv(self.anchor)
        self.matrices={};self.binds={};self.rows=[];self.desired=[]
    def ancestor(self,name):
        seen=set()
        while name not in self.shell.mapping and name in self.source and name not in seen:
            seen.add(name);name=self.source[name]['parent']
        if name not in self.shell.mapping:raise ValueError('未映射的头部变形骨骼：'+str(name))
        return name
    def add(self,obj,world,original,eye_groups):
        rows=[];desired=[]
        for v in obj.data.vertices:
            point=world[:3,:3]@np.array(v.co[:])+world[:3,3];row={};q=np.zeros(3);total=0.
            for g in v.groups:
                name=obj.vertex_groups[g.group].name
                if name not in self.source or g.weight<1e-8:continue
                ancestor=self.ancestor(name);dest=self.shell.mapping[ancestor]
                q+=np.array(self.shell.desired(Vector(point),ancestor))*g.weight;total+=g.weight
                if name in eye_groups:key='EyeTarget'+['L','R'][eye_groups[name]]
                else:
                    key=PREFIX+dest
                    if key not in self.matrices:
                        self.binds[key]=np.linalg.inv(np.array(self.shell.bind[dest]))@self.anchor
                        self.matrices[key]=self.inverse@np.array(self.shell.runtime[dest])@self.binds[key]
                row[key]=row.get(key,0.)+g.weight
            if total<1e-6:raise ValueError('头部顶点没有有效骨骼权重')
            q=self.inverse@np.r_[U@(q/total),1.]
            rows.append({k:w/total for k,w in row.items()});desired.append(U.T@q[:3])
        self.rows.extend(rows[i] for i in original);self.desired.extend(desired[i] for i in original)
    def prebind(self,vertices,deltas,normals):
        # Invert the exact weighted neutral native skin matrix, just as the
        # already accepted outfit pipeline does. Both sides of the neck seam
        # then use the same original PMX weights and native body transforms.
        matrices=np.array([sum((self.matrices.get(k,np.eye(4))*w for k,w in row.items()),np.zeros((4,4))) for row in self.rows])
        inv=np.linalg.inv(matrices);v=vertices@U.T;v=np.einsum('nij,nj->ni',inv[:,:3,:3],v)+inv[:,:3,3]
        d=np.einsum('nij,knj->kni',inv[:,:3,:3],deltas@U.T)
        n=np.einsum('nji,nj->ni',matrices[:,:3,:3],np.array(normals)@U.T);n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-20)
        return v@U,d@U,(n@U).tolist()
    def evidence(self):
        return dict(bindings={k:k[len(PREFIX):] for k in self.binds},mixed_vertices=sum(len(row)>1 for row in self.rows),neck_vertices=sum(any(k==PREFIX+'cf_j_neck' and w>1e-7 for k,w in row.items()) for row in self.rows),body_parameters_changed=False)
