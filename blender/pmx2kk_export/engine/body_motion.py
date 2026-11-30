"""Separate fitted neutral anatomy from animated bone scale.
The measured surface is rebased without changing a single neutral world point.
Bone lengths are translations; no absolute rotation override is emitted.
"""
import numpy as np
from core import write_json,read_json,fingerprint


def apply_rest(model,profile):
    info=profile.get('motion_safe_rest')
    if not info:return
    if fingerprint(info['path'])!=info['sha256']:raise ValueError('Body rest artifact changed')
    data=np.load(info['path']);model.base_vertices=data['vertices'];model.bind=data['bind'];model.shape=np.zeros_like(model.shape)


def rebase(model,profile,job):
    values=profile['body_parameters'];mods={m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']}
    global_scale=float(profile.get('global_character_scale',1.))
    old=model.pose(values,mods);points=model.mesh(values,mods);local=model.local(values);safe=old.copy();new=dict(mods)
    moving={i for i,n in enumerate(model.names) if n.startswith(('cf_j_','cf_d_')) or n=='cf_s_head'}
    paths=set(moving)
    for i in list(moving):
        while model.parent[i]>=0:i=int(model.parent[i]);paths.add(i)
    # Only body rig bones and their ancestor chain. Source face interface bones,
    # look-at targets and accessory objects keep their own local animation.
    selected=paths|{i for i,n in enumerate(model.names) if n.startswith('cf_s_')}
    for i in model.order:
        n=model.names[i];parent=int(model.parent[i]);pw=safe[parent] if parent>=0 else np.eye(4)
        if i not in selected:
            prev=np.linalg.solve(old[parent],old[i]) if parent>=0 else old[i]
            safe[i]=pw@prev;continue
        m=dict(new.get(n,{}));m.pop('rotation',None)
        scale=np.linalg.norm(local[i,:3,:3],axis=0);rot=local[i,:3,:3]/scale[None,:]
        # Every ancestor of an animated joint is unit-scale. Render-only shape
        # bones retain measured column lengths, now outside the motion chain.
        wanted=np.ones(3)*(global_scale if parent<0 else 1.) if i in paths else np.linalg.norm(old[i,:3,:3],axis=0)/np.linalg.norm(pw[:3,:3]@rot,axis=0)
        factor=wanted/scale
        if n in ['cf_j_hand_L','cf_j_hand_R']:factor/=np.array([1.,.9,.9])
        position=np.linalg.solve(pw,np.r_[old[i,:3,3],1])[:3]
        m.update(scale=factor.tolist(),position=(position-local[i,:3,3]).tolist(),length=1.)
        new[n]=m;l=local[i].copy();l[:3,:3]=rot*wanted[None,:];l[:3,3]=position;safe[i]=pw@l
    verified=model.pose(values,new)
    if np.max(abs(verified-safe))>1e-7:raise ValueError('Motion-safe skeleton composition mismatch')
    pivot_error=max(np.linalg.norm(safe[i,:3,3]-old[i,:3,3]) for i in selected)
    gram=np.swapaxes(safe[list(paths),:3,:3],1,2)@safe[list(paths),:3,:3]
    metric_error=float(np.max(abs(gram/(global_scale*global_scale)-np.eye(3))))
    if pivot_error>1e-6 or metric_error>2e-4:raise ValueError('Unsafe joint metric after rebase')
    skin=old[model.body_bones]@model.bind;bind=np.linalg.inv(safe[model.body_bones])
    artifact=(job/'body-rest.npz').resolve();np.savez_compressed(artifact,vertices=points,bind=bind,prior_skin=skin)
    profile['motion_safe_rest']=dict(path=str(artifact),sha256=fingerprint(artifact),method='fitted neutral surface rebase; one uniform avatar scale and unit-scale animated descendants; measured joint translations; native rotations retained',uniform_avatar_scale=global_scale,maximum_pivot_change=float(pivot_error),maximum_joint_metric_error=metric_error,joint_bones=[model.names[i] for i in sorted(paths)],preserved_vertices=len(points),original_bones=[model.names[i] for i in model.body_bones])
    U=np.array([[-1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1.]])
    h=model.ids['cf_s_head'];prior=np.array(profile.get('head_normalization_correction',np.eye(4)))
    profile['head_normalization_correction']=(U.T@np.linalg.solve(safe[h],old[h])@U@prior).tolist()
    profile['modifiers']=[dict(bone=n,**m) for n,m in new.items()]
    apply_rest(model,profile)
    err=float(np.linalg.norm(model.mesh(values,new)-points,axis=1).max())
    if err>1e-6:raise ValueError('Neutral surface changed during rebase')
    profile['motion_safe_rest']['maximum_neutral_surface_change']=err
    return profile


def runtime_fields(profile):
    info=profile.get('motion_safe_rest')
    if not info:return {}
    data=np.load(info['path'])
    return dict(rebased=True,rest_vertices=data['vertices'].ravel().tolist(),rest_skin=[dict(values=m.ravel().tolist()) for m in data['prior_skin']])
