"""Restore the current PMX's imported unit scale after normalized shape fitting.
A single uniform root scale commutes with native joint rotations.
"""
import numpy as np


def apply(model,profile,recipe,geometry):
    mode=recipe['settings'].get('height_mode','SOURCE')
    if mode not in ['SOURCE','NORMALIZED']:raise ValueError('Unknown height mode: '+str(mode))
    previous=float(profile['uniform_source_scale']);factor=1./previous if mode=='SOURCE' else 1.
    if not np.isfinite(factor) or factor<=0:raise ValueError('Invalid measured source height scale')
    roots=[model.names[i] for i in model.order if model.parent[i]<0]
    if len(roots)!=1:raise ValueError('Height restoration requires a single calibrated body root')
    root=roots[0];mods={m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']};before=model.pose(profile['body_parameters'],mods)
    origin=before[model.ids[root],:3,3].copy()
    if np.linalg.norm(origin)>1e-6:raise ValueError('Character root is not at the calibrated origin')
    m=mods.setdefault(root,{});m['scale']=(np.array(m.get('scale',[1.,1.,1.]))*factor).tolist()
    profile['modifiers']=[dict(bone=n,**v) for n,v in mods.items()]
    profile['uniform_source_scale']*=factor;profile['source_uniform_offset']=(np.array(profile['source_uniform_offset'])*factor).tolist()
    hand=profile.get('hand_fit',{})
    for side,frame in hand.get('frames',{}).items():
        frame=np.array(frame);frame[:3,:]*=factor;hand['frames'][side]=frame.tolist()
    for name,q in hand.get('targets',{}).items():hand['targets'][name]=(np.array(q)*factor).tolist()
    for segment in hand.get('segments',[]):
        for key in ['source_length','predicted_length','before_length']:segment[key]*=factor
    if 'maximum_predicted_pivot_error' in hand:hand['maximum_predicted_pivot_error']*=factor
    for metric in profile.get('metrics',[]):
        for key in ['target','predicted']:metric[key]*=factor
        metric['before_error_percent']=100*(metric['before']/metric['target']-1)
    after=model.pose(profile['body_parameters'],mods)
    error=float(np.max(abs(after[:,:3,:]-before[:,:3,:]*factor)))
    if error>1e-6:raise ValueError('Uniform height restoration changed relative rig proportions')
    points=geometry['points'];source_span=float(points['cf_j_head'][1]-(points['cf_j_foot_L'][1]+points['cf_j_foot_R'][1])/2)
    def span(world):return float(world[model.ids['cf_j_head'],1,3]-(world[model.ids['cf_j_foot_L'],1,3]+world[model.ids['cf_j_foot_R'],1,3])/2)
    profile['global_character_scale']=factor
    profile['height_fit']=dict(mode=mode,root_bone=root,uniform_root_scale=factor,source_import_scale=recipe['settings']['import_scale'],source_head_to_ankle_span=source_span,normalized_rig_span=span(before),restored_rig_span=span(after),net_source_geometry_scale=profile['uniform_source_scale'],maximum_uniform_transform_error=error,scope='Preserve PMX geometry at the selected import-unit conversion, not a height inferred from character identity; normalized shape-fit diagnostics remain in their original fitting space.')
    return profile
