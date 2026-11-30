"""Per-PMX fitting. Only the target game's neutral rig/response is cached."""
from pathlib import Path
if __package__:
    from .core import read_json, write_json, fingerprint
else:
    from core import read_json, write_json, fingerprint


def environment(recipe):
    explicit=recipe['settings'].get('fit_environment','')
    options=[Path(explicit)] if explicit else [Path(recipe['output'])/'_calibration/environment.json',Path(__file__).resolve().parents[2]/'work/calibration/environment.json']
    path=next((p for p in options if p.is_file()),None)
    if path is None:raise ValueError('自动求解需要本机 KK 环境校准；请指定 fit_environment，不能套用其他人物配置')
    data=read_json(path)
    if Path(data['game']).resolve()!=Path(recipe['game']).resolve():raise ValueError('校准对应另一个 KK 安装')
    for row in data['dependencies']:
        if fingerprint(Path(recipe['game'])/row['path'])!=row['sha256']:raise ValueError('KK 资源/插件改变，请重新校准：'+row['path'])
    for row in data.get('calibration_artifacts',[]):
        if fingerprint(row['path'])!=row['sha256']:raise ValueError('共享校准文件已变化，请重新校准：'+row['path'])
    return data,path


def prepare_body(recipe,job,inspect,head_report):
    from body_fit import skeletal_fit,fit_surface
    from body_sections import source_geometry,measure_source
    from body_response import DenseBodyModel
    if recipe['settings'].get('proportion_mode','PROFILE')=='OFF':
        recipe['settings']['abmx_profile']='';return
    if recipe['settings'].get('proportion_mode','PROFILE')!='AUTO':return
    env,path=environment(recipe)
    if not env.get('body_response') or not env.get('body_baseline'):raise ValueError('0.3.4 身体拟合需要本机原生身体响应校准')
    model=DenseBodyModel(env['body_response'],env['body_baseline'])
    geometry=source_geometry(recipe,inspect);sections=measure_source(geometry);write_json(job/'source-body-sections.json',dict(sections=sections))
    profile=fit_surface(model,skeletal_fit(inspect,recipe,model,head_report),sections)
    if recipe['settings'].get('face_mode')=='SOURCE':
        from body_neck import fit_neck
        profile=fit_neck(model,profile,geometry,sections)
    from body_hand import fit_hands
    profile=fit_hands(model,profile,geometry)
    from body_foot import apply_after_body_fit
    profile=apply_after_body_fit(model,profile,geometry)
    from body_height import apply as restore_height
    profile=restore_height(model,profile,recipe,geometry)
    # Native-face modes do not embed the source-head runtime/body descriptor.
    # Only rebase when the matching runtime can apply the baked native mesh.
    if recipe['settings'].get('face_mode')=='SOURCE':
        from body_motion import rebase
        profile=rebase(model,profile,job)
    # Bind the exported source shell to THIS fitted neutral skeleton. Inverting
    # a weighted old-rest matrix only cancels the neutral pose; it is not a
    # per-bone bind and produces wrong mixed-weight deformation after rotation.
    import numpy as np
    neutral=model.pose(profile['body_parameters'],{m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']})
    template_names=read_json(env['bind'])['bind_matrices']
    fitted_bind={name:(neutral[model.ids[name]].ravel().tolist() if name in model.ids else value) for name,value in template_names.items()}
    profile.update(bind_matrices=fitted_bind,source_bind_policy='per-bone fitted neutral; one common character-space rest geometry',preserve_source_shell=True,
                   environment=str(path),environment_sha256=fingerprint(path),
                   measurement_source='current PMX import / current anatomical bone mapping',
                   inspect_sha256=fingerprint(job/'inspect.json'),
                   bone_overrides=recipe.get('bone_overrides',{}),geometry_settings={k:v for k,v in recipe['settings'].items() if k in ['height_mode', 'face_skin_match', 'import_scale', 'body_width', 'face_strength', 'hair_scale', 'hair_offset', 'hood_cut', 'hair_physics', 'damping', 'stiffness', 'elasticity', 'inertia', 'outline', 'simplify_large_meshes']})
    if recipe['settings'].get('face_mode')=='SOURCE':
        from body_seam import build as build_seam
        write_json(job/'body-seam.json',build_seam(model,profile,geometry))
    snapshot_path=(job/'auto-target-rig.json').resolve()
    snapshot=model.snapshot(profile['body_parameters'],{m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']});snapshot.update(source_sha256=profile['source_sha256'],modifiers=profile['modifiers']);write_json(snapshot_path,snapshot)
    profile['target_rig_snapshot']=str(snapshot_path);profile['target_rig_sha256']=fingerprint(snapshot_path)
    profile_path=(job/'auto-abmx.json').resolve();write_json(profile_path,profile)
    recipe['settings']['abmx_profile']=str(profile_path)
    write_json(job/'recipe.json',recipe)
