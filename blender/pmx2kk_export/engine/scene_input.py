"""Versioned scene adapter. No PMX reader is reachable from this path."""
import re
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from core import read_json, fingerprint, map_bones


def source(path):
    data=read_json(path)
    if data.get('schema')!='pmx2kk.scene/1':raise ValueError('不支持的 Blender 场景快照')
    return data


def physics(path):
    data=source(path)['physics']
    return SimpleNamespace(**{k:[SimpleNamespace(**v) for v in data[k]] for k in ('bones','rigids','joints')})


def body_geometry(recipe,report):
    data=source(recipe['source']);path=Path(recipe['source']).parent/data['geometry']
    if fingerprint(path)!=data['geometry_sha256']:raise ValueError('场景几何快照已改变')
    mapping,anchors,missing=map_bones(report['bones'],recipe.get('bone_overrides'))
    parents={b['name']:b['parent'] for b in report['bones']};native={}
    for name in parents:
        n=name;seen=set()
        while n not in mapping and n in parents and n not in seen:seen.add(n);n=parents[n]
        native[name]=mapping.get(n,'')
    vertices=[];normals=[];triangles=[];weights=[];body=[];face=[];skin=[];proxy=[];vertex_offset=face_offset=0
    reports={m['id']:m for m in report['materials']}
    with np.load(path,allow_pickle=False) as arrays:
        for row in data['materials']:
            key=row['id'];q=arrays['positions_'+key][:,[0,2,1]]*[-1,1,-1];n=arrays['normals_'+key][:,[0,2,1]]*[-1,1,-1];t=arrays['triangles_'+key]
            vertices.extend(q);normals.extend(n);triangles.extend(t+vertex_offset)
            for w in row['weights']:
                merged={}
                for name,value in w:
                    dest=native.get(name,'');merged[dest]=merged.get(dest,0)+value
                weights.append(merged)
            ids=list(range(face_offset,face_offset+len(t)));role=recipe['materials'][key]
            if role in ['BODY','FACE'] and reports[key]['opacity']>1e-6:
                body.extend(ids)
                if role=='FACE':face.extend(ids)
                if role=='FACE' or re.search(r'肌|皮肤|皮膚|skin|手臂',row['name'],re.I):skin.extend(ids)
                elif re.search(r'body|^体$|身体|素体|stocking|タイツ|ストッキング',row['name'],re.I):proxy.extend(ids)
            vertex_offset+=len(q);face_offset+=len(t)
    points={n:np.array(next(b['head'] for b in report['bones'] if b['name']==a))[[0,2,1]]*[-1,1,-1] for n,a in anchors.items()}
    return dict(vertices=np.array(vertices),normals=np.array(normals),triangles=np.array(triangles,dtype=int),weights=weights,points=points,
                **{k+'_triangles':np.array(v,dtype=int) for k,v in [('body',body),('face',face),('skin',skin),('proxy',proxy)]})
