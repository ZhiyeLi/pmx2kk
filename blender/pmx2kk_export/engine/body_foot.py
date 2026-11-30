"""Fit foot surface size without equating PMX IK tips to native toe joints."""
import numpy as np

def footprint_scale(model,geometry,side,source_scale):
    parents={n:model.rows[n]['parent'] for n in model.names}
    foot='cf_j_foot_'+side;toe='cf_j_toes_'+side
    family=[]
    for i in model.body_bones:
        n=model.names[i];seen=set()
        while n in parents and n not in seen and n!=foot:seen.add(n);n=parents[n]
        family.append(n==foot)
    strength=(np.array(family)[model.indices]*model.weights).sum(1)
    points=model.mesh(np.full(model.count,.5))[strength>.8]
    native_depth=float(np.quantile(points[:,2],.99)-np.quantile(points[:,2],.01))
    if geometry is None:return 1.,dict(evidence='native fallback; source surface unavailable')
    v=geometry['vertices'];tri=geometry['triangles']
    weight=np.array([r.get(foot,0)+r.get(toe,0) for r in geometry['weights']])
    for key,kind in [('skin_triangles','observed skin'),('proxy_triangles','body proxy'),('body_triangles','shoe envelope')]:
        ids=np.unique(tri[geometry[key]]);ids=ids[weight[ids]>.8]
        if len(ids)<12:continue
        depth=float(np.quantile(v[ids,2],.99)-np.quantile(v[ids,2],.01))*source_scale
        if depth<1e-4:continue
        ratio=depth/native_depth
        # A shoe is only an upper bound. Never enlarge the naked foot to fill a boot.
        if kind!='observed skin':ratio=min(1.,ratio)
        if not .45<ratio<1.8:return 1.,dict(evidence='rejected non-anatomical surface extent',ratio=ratio)
        return ratio,dict(evidence=kind,native_depth=native_depth,source_depth=depth,ratio=ratio)
    return 1.,dict(evidence='native fallback; no reliable foot surface')


def apply_after_body_fit(model,profile,geometry):
    """Keep the 0.3.4 body solution independent of toe-IK conventions."""
    mods={m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']}
    baseline=model.pose(np.full(model.count,.5));evidence={}
    for side in ['L','R']:
        foot='cf_j_foot_'+side;toe='cf_j_toes_'+side
        ratio,evidence[side]=footprint_scale(model,geometry,side,profile['uniform_source_scale'])
        world=model.pose(profile['body_parameters'],mods);i=model.ids[foot]
        desired=np.linalg.norm(baseline[i,:3,:3],axis=0)*ratio
        mods.setdefault(foot,{})['scale']=(np.array(mods.get(foot,{}).get('scale',[1.,1.,1.]))*desired/np.linalg.norm(world[i,:3,:3],axis=0)).tolist()
        if toe in mods:
            mods[toe].pop('position',None)
            if not mods[toe]:del mods[toe]
    profile['modifiers']=[dict(bone=k,**v) for k,v in mods.items()]
    profile['foot_fit']=evidence;profile['metrics']=[m for m in profile['metrics'] if m['metric']!='foot']
    profile['foot_correction_scope']='post-solve feet only; native sliders and all non-foot modifiers from 0.3.4 solve preserved'
    return profile
