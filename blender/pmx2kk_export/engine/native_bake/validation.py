"""Check what the actual native game loaded before publishing either file."""
import json
import zipfile
from pathlib import Path
import numpy as np
from . import mesh_payload as mp


def snapshot(folder):
    folder = Path(folder)
    scene = json.loads((folder / 'scene.json').read_text())
    nodes = {n['path']: n for n in scene['nodes']}
    return folder, scene, nodes


def mesh(snapshot, prefix):
    folder, scene, nodes = snapshot
    row = next(m for m in scene['meshes'] if m['name'].startswith(prefix))
    data = mp.read(folder / row['file'])
    worlds = [np.asarray(nodes[p]['world']).reshape(4, 4, order='F') for p in row['bones']]
    return data, mp.skin(data, worlds), mp.points(data, worlds)


def validate(workspace, reference, standard, verified):
    workspace = Path(workspace)
    ref = snapshot(reference)
    actual = snapshot(verified)
    spec = json.loads((workspace / 'assets/assets.json').read_text())
    face, skin, positions = mesh(actual, 'PM51_face')
    body, _, body_positions = mesh(actual, 'PM51_body')
    original, old_skin, old_positions = mesh(ref, 'PMX2KK_SourceHead')
    n = len(old_positions)
    if len(positions) != n or not np.isfinite(positions).all():
        raise ValueError('Native face geometry is invalid')
    from .head_quality import geometry, textures
    preservation=geometry(original,face)
    original_body,_,_=mesh(ref,'PMX2KK_body')
    geometry(original_body,body)
    neutral_error = float(np.linalg.norm(positions[:n] - old_positions, axis=1).max())
    if neutral_error > .001:
        raise ValueError('原生头部绑定与拟合参考不一致：最大偏差 %.3f mm' % (neutral_error * 1000))
    if [s[0] for s in face['shapes']] != [s[0] for s in original['shapes']]:
        raise ValueError('Native facial expression channels changed')
    expression_error = 0.
    from .blend_shapes import check_frames
    face_item=next(i for i in spec['items'] if i['kind']=='face')
    progressive=check_frames(mp.read(face_item['file']),face)
    seam = json.loads((workspace / 'assets/seam-contract.json').read_text())
    if seam.get('policy')!='SOURCE_HEAD_UNMODIFIED' or seam['face_added_vertices'] or seam['moved_triangles']:
        raise ValueError('原始头颈保护校验失败：不允许平滑补面')
    lower = seam['lower_join']
    upper = seam['upper_join']
    seam_error = 0.
    for i, (_, _, delta) in enumerate(face['shapes']):
        world_delta = np.einsum('nij,nj->ni', skin[:, :3, :3], delta)
        old_delta = np.einsum('nij,nj->ni', old_skin[:, :3, :3], original['shapes'][i][2])
        expression_error = max(expression_error, float(np.linalg.norm(world_delta[:n] - old_delta, axis=1).max()))
        changed = positions + world_delta
        for p in lower:
            seam_error = max(seam_error, float(np.linalg.norm(changed[p['face']] - body_positions[p['body']])))
        for p in upper:
            seam_error = max(seam_error, float(np.linalg.norm(changed[p['face']] - changed[p['source']])))
    if expression_error > .001 or seam_error > .0001:
        raise ValueError('原生表情或接缝连续性校验失败：%g / %g m' % (expression_error, seam_error))
    colliders = json.loads((Path(verified) / 'colliders.json').read_text())
    expected = json.loads((workspace / 'assets/collision-fit.json').read_text())
    maximum_transform_error = 0.
    generated = [r for r in colliders['chains'] if '/PM51_' in r['root']]
    for row in expected['colliders']:
        matches = [c for c in colliders['colliders'] if c['name'] == row['name']]
        if len(matches) != 1:
            raise ValueError('Ambiguous native collider: ' + row['name'])
        c = matches[0]
        parent = np.asarray(actual[2][c['parent']]['world']).reshape(4, 4, order='F')
        local = np.linalg.inv(parent) @ np.asarray(c['world']).reshape(4, 4, order='F')
        error = float(np.abs(local - np.asarray(row['expected_local']).reshape(4, 4, order='F')).max())
        maximum_transform_error = max(maximum_transform_error, error)
        if generated and not any(c['id'] in d['collider_ids'] for d in generated):
            raise ValueError('Unbound native collider: ' + row['name'])
    if maximum_transform_error > .0001:
        raise ValueError('原生碰撞体配置未正确加载')
    chain_count = sum(len(item['chains']) for item in spec['items'])
    if len(generated) != chain_count:
        raise ValueError('原生物理链数量变化：%s / %s' % (len(generated), chain_count))
    if (workspace/'assets/editing.json').exists():
        hair_rows=[r for r in actual[1]['meshes'] if r['enabled'] and r['name'].startswith('PM51_hair')]
        if len(hair_rows)!=1 or 'ca_slot00' not in hair_rows[0]['path']:
            raise ValueError('Hair must be loaded exactly once in accessory slot 1')
        face_rows=[r for r in actual[1]['meshes'] if r['enabled'] and r['name'].startswith('PM51_face')]
        if not face_rows or any('face' not in n.lower() for r in face_rows for n in r['materials']):
            raise ValueError('Face materials are not visible in the Material Editor face filter')
    with zipfile.ZipFile(workspace / 'output/Character.zipmod') as z:
        if any(n.lower().endswith('.dll') for n in z.namelist()):
            raise ValueError('Unexpected DLL in native asset package')
        item=next(i for i in spec['items'] if i['kind']=='face')
        preservation['textures']=textures(z.read('abdata/chara/pmx2kk/'+spec['key']+'n51/face.unity3d'),
                                          'PM51_face_'+spec['key'],item['textures'])
    return dict(schema=1,custom_runtime_required=False,game_loaded_without_custom_runtime=True,
                body_vertices=len(body_positions),face_vertices=len(positions),expression_count=len(face['shapes']),
                neutral_face_max_error_m=neutral_error,expression_max_error_m=expression_error,
                progressive_eyes=progressive,
                source_head_preservation=preservation,neck_connection_deferred=True,
                seam_max_error_m=None,collision_transform_max_error=maximum_transform_error,
                calibrated_colliders=len(expected['colliders']),dynamic_chains=chain_count,
                scope='Single-character native load and geometry checks, not full visual pose acceptance')
