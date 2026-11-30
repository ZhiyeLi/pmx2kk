"""Closed-eyelid surface constraint in head coordinates, independent of PMX identity."""
import numpy as np

def occlusion_system(response,x,margin=.001,weight=400.):
    skin=response['cf_O_face'];face=skin['base']+skin['delta']@x
    tri=skin['triangles'];v=face[tri];edge1=v[:,1]-v[:,0];edge2=v[:,2]-v[:,0]
    determinant=edge1[:,0]*edge2[:,1]-edge1[:,1]*edge2[:,0]
    valid=(abs(determinant)>1e-10)&(v[:,:,2].min(1)>.035)
    tri=tri[valid];v=v[valid];edge1=edge1[valid];edge2=edge2[valid];determinant=determinant[valid]
    aa=[];bb=[];report={}
    for side in ['L','R']:
        eye=response['cf_Ohitomi_'+side];points=eye['base']+eye['delta']@x
        d=points[:,None,:2]-v[None,:,0,:2]
        u=(d[:,:,0]*edge2[None,:,1]-d[:,:,1]*edge2[None,:,0])/determinant
        w=(edge1[None,:,0]*d[:,:,1]-edge1[None,:,1]*d[:,:,0])/determinant
        inside=(u>=-1e-6)&(w>=-1e-6)&(u+w<=1+1e-6)
        z=v[None,:,0,2]+u*edge1[None,:,2]+w*edge2[None,:,2]
        z=np.where(inside,z,-np.inf);indices=np.argmax(z,axis=1)
        covered=np.any(inside,axis=1)
        if not np.all(covered):raise ValueError('Iris extends outside the closed facial surface; manual head review required')
        k=np.arange(len(points));surface_z=z[k,indices];penetration=points[:,2]-surface_z
        report['blink_penetration_'+side]=float(max(0.,penetration.max()))
        violation=penetration+margin;active=violation>0
        if not np.any(active):continue
        k=k[active];t=indices[active];bary=np.column_stack([1-u[k,t]-w[k,t],u[k,t],w[k,t]])
        face_delta=np.sum(skin['delta'][tri[t]]*bary[:,:,None,None],axis=1)
        normal=np.cross(edge1[t],edge2[t]);normal/=normal[:,2,None]
        jacobian=np.einsum('ncp,nc->np',eye['delta'][active]-face_delta,normal)
        factor=np.sqrt(weight/len(points));aa.append(jacobian*factor);bb.append((jacobian@x-violation[active])*factor)
    return (np.vstack(aa),np.concatenate(bb),report) if aa else (np.zeros((0,len(x))),np.zeros(0),report)
