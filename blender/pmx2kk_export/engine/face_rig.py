"""Nonlinear native facial hierarchy and skinning, calibrated in the local game."""
from pathlib import Path
import struct
import numpy as np
from facefit import read_meshes,groups_for_target,_system,_bounded_quadratic


class Binary:
    def __init__(self,path):self.f=open(path,'rb')
    def integer(self):return struct.unpack('<i',self.f.read(4))[0]
    def array(self,count):return np.frombuffer(self.f.read(count*4),dtype='<f4').astype(float)
    def string(self):
        length=0
        for shift in range(0,35,7):
            b=self.f.read(1)[0];length|=(b&127)<<shift
            if b<128:break
        return self.f.read(length).decode('utf-8')


def read_rig(path):
    r=Binary(path)
    try:
        if r.integer()!=20261128:raise ValueError('Unexpected rig calibration')
        n=r.integer();names=[];parents=[];trs=[];world=[]
        for i in range(n):
            names.append(r.string());parents.append(r.integer());trs.append(r.array(9));world.append(r.array(16).reshape(4,4))
        return names,np.array(parents),np.array(trs),np.array(world)
    finally:r.f.close()


def matrices(trs):
    # Unity Quaternion.Euler uses Z, then X, then Y rotations.
    radians=np.deg2rad(trs[:,3:6]);c=np.cos(radians);s=np.sin(radians);n=len(trs)
    rotations=[]
    for axis in range(3):
        a=np.tile(np.eye(3),(n,1,1));j,k=[i for i in range(3) if i!=axis]
        sign=-1 if axis==1 else 1
        a[:,j,j]=c[:,axis];a[:,k,k]=c[:,axis];a[:,j,k]=-sign*s[:,axis];a[:,k,j]=sign*s[:,axis];rotations.append(a)
    rot=rotations[1]@rotations[0]@rotations[2]
    result=np.tile(np.eye(4),(n,1,1));result[:,:3,:3]=rot*trs[:,None,6:9];result[:,:3,3]=trs[:,:3]
    return result


class FaceRig:
    names_to_fit=['cf_O_face','cf_O_eyeline','cf_Ohitomi_L','cf_Ohitomi_R','cf_O_mayuge','cf_Ohitomi_L02','cf_Ohitomi_R02']
    def __init__(self,directory,control_file):
        self.directory=Path(directory)
        if not (self.directory/'complete.txt').exists():raise ValueError('Nonlinear face calibration incomplete')
        self.names,self.parent,self.base,expected=read_rig(self.directory/'base.rig')
        self.indices={n:i for i,n in enumerate(self.names)};self.plus=[];self.minus=[]
        for i in range(52):
            ends=[]
            for side in range(2):
                names,parent,trs,world=read_rig(self.directory/f'native-{i}-{side}.rig')
                if names!=self.names or np.any(parent!=self.parent):raise ValueError('Head hierarchy changed while sampling')
                diff=trs-self.base;diff[:,3:6]=(diff[:,3:6]+180)%360-180;ends.append(diff)
            self.minus.append(-ends[0]/.5);self.plus.append(ends[1]/.5)
        self.plus=np.stack(self.plus,axis=-1);self.minus=np.stack(self.minus,axis=-1)
        self.controls=[]
        for line in Path(control_file).read_text(encoding='utf-8-sig').splitlines():
            name,kind,axis,step,bones=line.split('|')
            self.controls.append((kind,int(axis),float(step),[self.indices[b] for b in bones.split(',')]))
        self.models={};base_meshes=read_meshes(self.directory/'base.bin')
        for name in self.names_to_fit:
            r=Binary(str(self.directory/'base.bin')+'.'+name+'.skin')
            try:
                if r.integer()!=20261128:raise ValueError('Unexpected skin calibration')
                count=r.integer();verts=r.array(count*3).reshape(-1,3);nb=r.integer();bone_ids=[];bind=[]
                for _ in range(nb):bone_ids.append(self.indices[r.string()]);bind.append(r.array(16).reshape(4,4))
                weights=np.frombuffer(r.f.read(count*32),dtype=np.dtype([('index','<i4',(4,)),('weight','<f4',(4,))])).copy()
                self.models[name]=dict(vertices=np.column_stack([verts,np.ones(count)]),bones=np.array(bone_ids),bind=np.array(bind),indices=weights['index'],weights=weights['weight'],triangles=base_meshes[name]['triangles'])
            finally:r.f.close()
        world=self.world(np.zeros(64));self.baseline_matrix_error=float(np.max(abs(world-expected)))
        if self.baseline_matrix_error>3e-5:raise ValueError('Face hierarchy reconstruction failed: '+str(self.baseline_matrix_error))
        neutral=self.pose(np.zeros(64));self.baseline_mesh_error=max(float(np.max(abs(neutral[n]-base_meshes[n]['vertices']))) for n in neutral)
        if self.baseline_mesh_error>3e-5:raise ValueError('Face skin reconstruction failed: '+str(self.baseline_mesh_error))

    def load_blink(self,directory):
        self.blink_delta={}
        for name,model in self.models.items():
            r=Binary(str(Path(directory)/'blink.bin')+'.'+name+'.skin')
            try:
                if r.integer()!=20261128:raise ValueError('Unexpected blink calibration')
                count=r.integer();points=r.array(count*3).reshape(-1,3)
                if count!=len(model['vertices']):raise ValueError('Blink topology mismatch')
                self.blink_delta[name]=points-model['vertices'][:,:3]
            finally:r.f.close()

    def adapt_face(self,current,reference):
        delta=np.asarray(current['unity_points'])-np.asarray(reference['unity_points'])
        if delta.shape!=self.models['cf_O_face']['vertices'][:,:3].shape:raise ValueError('Native face topology differs from calibration')
        # Sculpt adds the same per-vertex delta to Basis and every expression.
        # Therefore it also adds that delta to the neutral pre-skin geometry.
        self.models['cf_O_face']['vertices'][:,:3]+=delta
        self.geometry_adaptation_max=float(np.max(np.linalg.norm(delta,axis=1)))

    def world(self,x):
        xx=x[:52];slope=np.where(xx[None,None,:]>=0,self.plus,self.minus)
        trs=self.base+np.sum(slope*xx[None,None,:],axis=-1)
        for value,(kind,axis,step,ids) in zip(x[52:],self.controls):
            if kind=='scale':trs[ids,6+axis]*=1+value*step
            else:trs[ids,axis]+=value*step
        local=matrices(trs);world=np.empty_like(local)
        for i,parent in enumerate(self.parent):
            if parent>=i:raise ValueError('Hierarchy is not in parent-before-child order')
            world[i]=world[parent]@local[i] if parent>=0 else local[i]
        return world

    def pose(self,x,blink=False):
        world=self.world(x);out={}
        for name,m in self.models.items():
            skin=world[m['bones']]@m['bind']
            vertices=m['vertices'].copy()
            if blink:vertices[:,:3]+=self.blink_delta[name]
            points=np.einsum('nvij,nj->nvi',skin[m['indices']],vertices)
            out[name]=np.sum(points*m['weights'][:,:,None],axis=1)[:,:3]
        return out

    def response(self,x,jacobian=True,blink=False):
        posed=self.pose(x,blink);count=len(x)
        if jacobian:
            shifted=[]
            for i in range(count):
                trial=x.copy();trial[i]+=.0005;shifted.append(self.pose(trial,blink))
        response={}
        for n,v in posed.items():
            delta=np.stack([(q[n]-v)/.0005 for q in shifted],axis=-1) if jacobian else np.zeros((*v.shape,count))
            response[n]=dict(base=v-delta@x if jacobian else v,delta=delta,triangles=self.models[n]['triangles'])
        return response


def fit_nonlinear(target,rig,mode='ABMX'):
    from face_occlusion import occlusion_system
    if not hasattr(rig,'blink_delta'):raise ValueError('Closed-eye geometry calibration is required')
    count=52 if mode=='NATIVE' else 64;x=np.zeros(count)
    neutral=rig.response(x,False);groups=groups_for_target(target,neutral)
    low=np.r_[np.full(52,-.5),np.full(count-52,-1.5)];high=np.r_[np.full(52,.5),np.full(count-52,2.5)]
    penalty=np.r_[np.full(52,.00045),np.full(count-52,.0009)]
    def score(candidate):
        response=rig.response(candidate,False);_,_,errors=_system(groups,response,np.zeros(count),count)
        _,residual,occlusion=occlusion_system(rig.response(candidate,False,True),np.zeros(count))
        cost=sum(g['weight']*errors[g['name']]**2 for g in groups)+float(np.sum((candidate*penalty)**2))+float(residual@residual)
        errors.update(occlusion)
        return cost,errors
    cost,before=score(x);history=[]
    for iteration in range(24):
        response=rig.response(x,True);a,b,errors=_system(groups,response,x,count)
        ca,cb,occlusion=occlusion_system(rig.response(x,True,True),x)
        a=np.vstack([a,ca]);b=np.r_[b,cb]
        trust=np.r_[np.full(52,.3),np.full(count-52,.65)]
        proposal=_bounded_quadratic(a,b,np.maximum(low,x-trust),np.minimum(high,x+trust),penalty,x)
        accepted=False
        for alpha in [1.,.5,.25,.125]:
            trial=x+(proposal-x)*alpha;newcost,newerrors=score(trial)
            if newcost<cost:
                change=float(np.max(abs(trial-x)));x=trial;cost=newcost;accepted=True;break
        history.append(dict(iteration=iteration,cost=cost,groups=errors,accepted=accepted))
        if not accepted or change<1e-4:break
    _,after=score(x)
    return dict(schema=2,source_sha256=target['source_sha256'],mode=mode,face=(.5+x[:52]).tolist(),extra=x[52:].tolist() if count>52 else [0.]*12,
                before_rmse=before,predicted_rmse=after,history=history,
                landmark_evidence={g['name']:g.get('evidence','source geometry') for g in groups},
                saturated_controls=np.where((abs(x-low)<1e-4)|(abs(x-high)<1e-4))[0].tolist(),
                method='calibrated local TRS / hierarchy / blendshape + linear blend skinning / bounded nonlinear fit with closed-eye occlusion',
                authored_geometry_adaptation_max=getattr(rig,'geometry_adaptation_max',0.),calibration_matrix_error=rig.baseline_matrix_error,calibration_mesh_error=rig.baseline_mesh_error,game_verified=False)
