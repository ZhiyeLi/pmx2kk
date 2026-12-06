"""Preserve face topology; transform authored expression vectors only."""
import json
import numpy as np
from . import mesh_payload as mp

def bake(base,items,reference,standard,config,reference_folder,skin_slots):
    out=base/'assets';item=next(i for i in items if i['kind']=='face')
    if any(len(config.get(k,[])) for k in ('added','triangles','changes','morph_anchors')):
        raise ValueError('旧的颈部补面缓存不能用于原始头模导出，请重新转换当前场景')
    face=mp.read(item['file']);linear=np.load(out/'face-linear.npy')
    if linear.shape!=(len(face['vertices']),3,3):raise ValueError('Face expression transform count changed')
    face['shapes']=[(n,w,np.einsum('nij,nj->ni',linear,d)) for n,w,d in face['shapes']]
    mp.write(item['file'],face)
    report=dict(schema=2,policy='SOURCE_HEAD_UNMODIFIED',
        face_original_vertices=len(face['vertices']),face_added_vertices=0,
        moved_triangles=0,lower_join=[],upper_join=[],body_transition_vertices=0,
        texture_gradient=False,connection_deferred=True,
        reason='Source topology, UVs and authored texture retained; no neck patch')
    (out/'seam-contract.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return report
