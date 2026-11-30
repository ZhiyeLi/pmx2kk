"""Fit measured PMX skeletal lengths to a measured native KK hierarchy.

Uses log-scale, bounded damped least squares. A calibration is a neutral runtime
snapshot, not an FBX bind-pose assumption. This initial mode changes proportions
through ABMX; it does not claim lossless PMX face geometry or clothing recovery.
"""
import numpy as np
from core import map_bones


class Skeleton:
    def __init__(self, rows):
        self.rows = {b['name']: b for b in rows}
        self.world = {n: np.array(b['matrix'], dtype=float).reshape(4, 4) for n, b in self.rows.items()}
        self.local = {n: np.linalg.solve(self.world[b['parent']], self.world[n])
                      if b['parent'] in self.world else self.world[n].copy() for n, b in self.rows.items()}

    def pose(self, modifiers):
        result = {}
        def resolve(name):
            if name in result:
                return result[name]
            local = self.local[name].copy()
            m = modifiers.get(name, {})
            local[:3, :3] *= np.array(m.get('scale', [1, 1, 1]))[None, :]
            local[:3, 3] = local[:3, 3] * m.get('length', 1) + np.array(m.get('position', [0, 0, 0]))
            parent = self.rows[name]['parent']
            result[name] = resolve(parent) @ local if parent in self.rows else local
            return result[name]
        for name in self.rows:
            resolve(name)
        return result


def measurements(points):
    def length(a,b):return float(np.linalg.norm(points[a]-points[b]))
    def pair(a,b):return sum(length('cf_j_'+a+'_'+s,'cf_j_'+b+'_'+s) for s in ['L','R'])/2
    hip=(points['cf_j_thigh00_L']+points['cf_j_thigh00_R'])/2
    return dict(upper_arm=pair('arm00','forearm01'),forearm=pair('forearm01','hand'),
                palm_width=pair('index01','little01'),thigh=pair('thigh00','leg01'),shin=pair('leg01','foot'),
                shoulder_width=length('cf_j_arm00_L','cf_j_arm00_R'),hip_width=length('cf_j_thigh00_L','cf_j_thigh00_R'),
                torso=float(np.linalg.norm(points['cf_j_neck']-hip)),
                upper_torso=length('cf_j_spine03','cf_j_neck'),lower_torso=length('cf_j_spine01','cf_j_spine03'),
                neck=length('cf_j_neck','cf_j_head'),foot=pair('foot','toes'))


def fit_profile(inspect, recipe, calibration, previous_fit):
    mapping,anchors,missing=map_bones(inspect['bones'],recipe.get('bone_overrides'))
    if missing:raise ValueError('Missing anatomical landmarks: '+str(missing))
    byname={b['name']: b for b in inspect['bones']}
    source={n:np.array(byname[a]['head'],dtype=float)[[0,2,1]]*[-1,1,-1] for n,a in anchors.items()}
    rig=calibrated_rig(calibration)
    base=rig.pose({});positions={n:m[:3,3] for n,m in base.items()}
    def height(points):return points['cf_j_head'][1]-(points['cf_j_foot_L'][1]+points['cf_j_foot_R'][1])/2
    scale=height(positions)/height(source)
    if not np.isfinite(scale) or scale<=0:raise ValueError('Invalid source height')
    target={k:v*scale for k,v in measurements(source).items()};before=measurements(positions);keys=list(target)
    if min(target.values())<=1e-6:raise ValueError('Degenerate anatomical landmark')
    controls=[(['cf_j_'+n+'_'+s for s in ['L','R']],'scale') for n in ['arm00','forearm01','hand','thigh00','leg01','foot']]
    controls += [(['cf_j_spine01'],'position_y'),(['cf_j_spine03'],'scale'),(['cf_j_spine02'],'length'),(['cf_j_spine01'],'scale'),(['cf_j_neck'],'scale'),(['cf_j_arm00_L','cf_j_arm00_R'],'length'),(['cf_j_thigh00_L','cf_j_thigh00_R'],'length')]
    def mods(x):
        out={}
        for (bones,kind),parameter in zip(controls,x):
            for b in bones:
                if kind=='position_y':out.setdefault(b,{})['position']=[0.,float(parameter)*.2,0.]
                else:
                    value=float(np.exp(parameter))
                    out.setdefault(b,{})[kind]=[value]*3 if kind=='scale' else value
        return out
    def residual(x):
        world=rig.pose(mods(x));metric=measurements({n:m[:3,3] for n,m in world.items()})
        return np.r_[np.log([metric[k]/target[k] for k in keys]),.015*x]
    x=np.zeros(len(controls));history=[]
    for _ in range(35):
        r=residual(x);loss=float(r@r);history.append(loss)
        jac=np.column_stack([(residual(x+np.eye(len(x))[i]*1e-4)-r)/1e-4 for i in range(len(x))])
        step=np.linalg.solve(jac.T@jac+np.eye(len(x))*.0001,-jac.T@r)
        accepted=False
        for alpha in [1,.5,.25,.125,.0625]:
            trial=np.clip(x+alpha*step,np.log(.25),np.log(4.))
            rr=residual(trial)
            if rr@rr < loss:x=trial;accepted=True;break
        if not accepted or np.linalg.norm(alpha*step)<1e-6:break
    modifiers=mods(x);posed=rig.pose(modifiers)
    # Cancel the OLD independent head affine at the common head root. This
    # retains eye/hair alignment while restoring a single source scale in XYZ.
    old=np.array(previous_fit['hair']['normalization']['scales'])[[0,2,1]]
    head=posed['cf_s_head'];head_scale=np.linalg.norm(head[:3,:3],axis=0)
    correction=scale/(head_scale*old)
    if np.any(correction<.4) or np.any(correction>2.5):raise ValueError('Implausible head correction; manual landmarks required')
    modifiers['cf_s_head']={'scale':correction.tolist()}
    # Align the source head pivot as well as eye geometry. Eye-only alignment
    # otherwise lowers the face relative to the neck/collar.
    posed=rig.pose(modifiers)
    sh=np.array(byname[anchors['cf_j_head']]['head'])
    hn=previous_fit['hair']['normalization']
    local_head=(sh*np.array(hn['scales'])+np.array(hn['offset']))[[0,2,1]]*[-1,1,-1]
    actual_head=(posed['cf_s_head']@np.r_[local_head,1])[:3]
    parent=rig.rows['cf_s_head']['parent']
    shift=np.linalg.solve(posed[parent][:3,:3],posed['cf_j_head'][:3,3]-actual_head)
    modifiers['cf_s_head']['position']=shift.tolist()
    # Keep ankle height stable after leg scaling; do not silently sink feet.
    posed=rig.pose(modifiers)
    old_y=(positions['cf_j_foot_L'][1]+positions['cf_j_foot_R'][1])/2
    new_y=(posed['cf_j_foot_L'][1,3]+posed['cf_j_foot_R'][1,3])/2
    parent=rig.rows['cf_j_hips']['parent'];parent_matrix=posed[parent]
    offset=np.linalg.solve(parent_matrix[:3,:3],np.array([0,old_y-new_y,0]))
    modifiers.setdefault('cf_j_hips',{})['position']=offset.tolist()
    # A length alone leaves the native toe pivot above/below the PMX shoe.
    # Match the complete source ankle-to-toe vector at the chosen uniform scale.
    posed=rig.pose(modifiers)
    for side in ['L','R']:
        toe='cf_j_toes_'+side;ankle='cf_j_foot_'+side
        if toe not in source or toe not in rig.rows:
            raise ValueError('Missing toe landmark for shoe alignment: '+toe)
        desired=posed[ankle][:3,3]+(source[toe]-source[ankle])*scale
        parent=rig.rows[toe]['parent']
        shift=np.linalg.solve(posed[parent][:3,:3],desired-posed[toe][:3,3])
        modifiers.setdefault(toe,{})['position']=shift.tolist()
    posed=rig.pose(modifiers);after=measurements({n:m[:3,3] for n,m in posed.items()})
    rows=[dict(metric=k,target=target[k],before=before[k],predicted=after[k],
               before_error_percent=100*(before[k]/target[k]-1),predicted_error_percent=100*(after[k]/target[k]-1)) for k in keys]
    profile=dict(schema=1,space='unity-parent-local',source_sha256=recipe['identity']['source_sha256'],
                 method='neutral runtime skeleton / bounded log-scale least squares',
                 modifiers=[dict(bone=k,**v) for k,v in modifiers.items()],uniform_source_scale=scale,
                 metrics=rows,loss_history=history,head_affine_compensation=correction.tolist(),
                 runtime_scale_corrections=calibration.get('runtime_scale_corrections', {}),game_verified=False,scope='skeletal proportions and shared head affine; native face topology remains approximate')
    return profile


def calibrated_rig(calibration):
    rig = Skeleton(calibration['bones'])
    for name, correction in calibration.get('runtime_scale_corrections', {}).items():
        correction = np.asarray(correction, dtype=float)
        if correction.shape != (3,) or not np.all(np.isfinite(correction)) or np.any(correction <= 0):
            raise ValueError('Invalid measured runtime correction: ' + name)
        rig.local[name][:3, :3] *= correction[None, :]
    return rig


def predict_snapshot(calibration, profile):
    """Forward model for shell compensation, explicitly distinct from a game dump."""
    rig = calibrated_rig(calibration)
    modifiers = {m['bone']: m for m in profile['modifiers']}
    if any(any(m.get('rotation', [0, 0, 0])) for m in modifiers.values()):
        raise ValueError('The proportion forward model does not support rotation modifiers')
    world = rig.pose(modifiers)
    return dict(predicted=True, source_sha256=profile['source_sha256'],
                modifiers=profile['modifiers'],
                bones=[dict(name=n, parent=rig.rows[n]['parent'],
                            matrix=m.ravel().tolist(), position=m[:3, 3].tolist())
                       for n, m in world.items()])
