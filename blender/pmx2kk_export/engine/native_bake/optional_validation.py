"""Check optional-body resources independently of the preserved source shell."""
import json
from pathlib import Path
import numpy as np
from .validation import snapshot,mesh
from .head_quality import geometry
from . import mesh_payload as mp

def articulated_gaps(actual,proof):
    """Exercise the loaded bind poses under neck/head rotations, offline."""
    records={}
    for prefix in ('PM51_face','PM51_body','PM54_neck')+(('PM55_headskin',) if proof.get('head_recovery',{}).get('source_skin_triangles') else ()):
        row=next(r for r in actual[1]['meshes'] if r['name'].startswith(prefix))
        data=mp.read(actual[0]/row['file']);records[prefix]=(row,data)
    worst=0.;count=0
    for name in ('cf_j_neck','cf_j_head'):
        node=next(n for n in actual[1]['nodes'] if n['name']==name);anchor=np.array(node['world']).reshape(4,4,order='F')
        for axis in range(3):
            for degrees in (-30,30):
                angle=np.deg2rad(degrees);r=np.eye(4);a,b=[i for i in range(3) if i!=axis]
                r[a,a]=r[b,b]=np.cos(angle);r[a,b]=-np.sin(angle);r[b,a]=np.sin(angle);delta=anchor@r@np.linalg.inv(anchor)
                posed={}
                for prefix,(row,data) in records.items():
                    worlds=[]
                    for path in row['bones']:
                        w=np.array(actual[2][path]['world']).reshape(4,4,order='F')
                        if path==node['path'] or path.startswith(node['path']+'/'):w=delta@w
                        worlds.append(w)
                    posed[prefix]=mp.points(data,worlds)
                if 'PM55_headskin' in posed:posed['PM51_face']=np.concatenate([posed['PM51_face'],posed['PM55_headskin']])
                for k,target in [('lower_join','PM51_body'),('upper_join','PM51_face')]:
                    field='body' if k=='lower_join' else 'face'
                    worst=max(worst,max(float(np.linalg.norm(posed['PM54_neck'][v['patch']]-posed[target][v[field]])) for v in proof[k]))
                count+=1
    if worst>.0001:raise ValueError('已加载网格的头颈转动蒙皮校验失败：%g m'%worst)
    return dict(tested_rotations=count,maximum_gap_m=worst,scope='offline skinning of actual loaded meshes, not an animation visual test')

def check_recovery(baseline,actual,proof):
    recovery=proof.get('head_recovery',{})
    if not recovery.get('source_skin_triangles'):return dict(restored_triangles=0)
    original,_,world=mesh(baseline,'PM51_outfit');restored,_,restored_world=mesh(actual,'PM55_headskin')
    ids=np.asarray(recovery['source_vertex_indices']);count=recovery['source_skin_triangles']
    if sum(len(t)//3 for t in restored['triangles'])!=count:raise ValueError('恢复的原始头颈面数量发生变化')
    if not np.array_equal(original['vertices']['v'][ids,6:8],restored['vertices']['v'][:,6:8]):raise ValueError('恢复头颈皮肤时改写了源 UV')
    error=float(np.linalg.norm(world[ids]-restored_world,axis=1).max())
    if error>.0001:raise ValueError('恢复头颈皮肤时改变了源面位置：%g m'%error)
    cloth,_,_=mesh(actual,'PM51_outfit')
    for slot,removed in enumerate(recovery['outfit_removed_triangles']):
        before=original['triangles'][slot].reshape(-1,3);remove=set(removed);expected=before[[i not in remove for i in range(len(before))]].ravel()
        if not np.array_equal(expected,cloth['triangles'][slot]):raise ValueError('衣装中的原始头颈面没有正确移除')
    return dict(restored_triangles=count,source_uv_unchanged=True,maximum_source_position_error_m=error,duplicate_outfit_faces_removed=True)

def validate(base_verified,source_verified,body_verified,proof):
    baseline=snapshot(base_verified);source=snapshot(source_verified)
    original,_,op=mesh(baseline,'PM51_face');head,_,sp=mesh(source,'PM51_face');geometry(original,head)
    head_error=float(np.linalg.norm(op-sp,axis=1).max())
    hidden,_,_=mesh(source,'PM54_source_only')
    if any(len(t) for t in hidden['triangles']):raise ValueError('原始模型模式仍显示原生身体面')
    if any(m['name'].startswith('PM54_neck') for m in source[1]['meshes']):raise ValueError('未选择身体时仍存在补颈面')
    result=dict(source_only_without_companion_loaded=True,head_max_error_m=head_error,head_recovery=check_recovery(baseline,source,proof))
    if body_verified:
        from PIL import Image
        actual=snapshot(body_verified);head,_,hp=mesh(actual,'PM51_face');geometry(original,head)
        head_error=max(head_error,float(np.linalg.norm(op-hp,axis=1).max()))
        body,_,bp=mesh(actual,'PM51_body');patch,_,pp=mesh(actual,'PM54_neck')
        if proof.get('head_recovery',{}).get('source_skin_triangles'):
            check_recovery(baseline,actual,proof);_,_,restored_points=mesh(actual,'PM55_headskin');hp=np.concatenate([hp,restored_points])
        if proof.get('body_attributes_file'):
            from .body_attributes import read as read_aux
            expected=read_aux(proof['body_attributes_file'],len(body['vertices']));actual_aux=body.get('aux',{})
            errors={}
            for key,array in expected.items():
                other=actual_aux.get(key,np.array([]))
                if array.shape!=other.shape:raise ValueError('身体原生材质通道丢失：'+key)
                error=float(np.abs(array-other).max()) if len(array) else 0.
                if error>1e-6:raise ValueError('身体原生材质通道被改写：'+key)
                errors[key]=error
            result['native_body_attribute_max_errors']=errors
        lower=max(np.linalg.norm(pp[r['patch']]-bp[r['body']]) for r in proof['lower_join'])
        upper=max(np.linalg.norm(pp[r['patch']]-hp[r['face']]) for r in proof['upper_join'])
        if lower>.0001 or upper>.0001:raise ValueError('身体侧连接未正确加载：%g / %g m'%(lower,upper))
        switch=json.loads((Path(body_verified)/'body-switch.json').read_text())
        if not all(switch.values()):raise ValueError('切换身体没有完整清理可选资源')
        body_row=next(r for r in actual[1]['meshes'] if r['name'].startswith('PM51_body'))
        with Image.open(Path(body_verified)/body_row['textures'][0]) as im:applied=np.asarray(im.convert('RGB')).astype(int)
        with Image.open(Path(body_verified)/'body-overlay-loaded.png') as im:loaded=np.asarray(im.convert('RGB')).astype(int)
        if applied.shape!=loaded.shape:raise ValueError('身体配色纹理分辨率发生变化')
        color_error=int(np.abs(applied-loaded).max())
        if color_error>2:raise ValueError('身体配色未完整应用：最大像素差 %d'%color_error)
        result.update(optional_body_loaded=True,body_switch=switch,bottom_gap_m=float(lower),top_gap_m=float(upper),body_color_max_channel_error=color_error,articulated_skinning=articulated_gaps(actual,proof))
    if head_error>.001:raise ValueError('可选身体影响了原始头模位置')
    result['head_max_error_m']=head_error
    return result
