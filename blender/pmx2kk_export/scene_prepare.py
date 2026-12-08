"""Evaluate only the isolated scene library, then feed the frozen KK converter."""
import hashlib
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from common import read_json, write_json, sha256


def load_library(directory):
    metadata = read_json(directory / 'scene.json')
    with bpy.data.libraries.load(str(directory / 'scene.blend'), link=False) as (src, dst):
        dst.objects = src.objects
    for obj in dst.objects:
        if obj:
            bpy.context.scene.collection.objects.link(obj)
    arm = bpy.data.objects.get(metadata['armature'])
    if not arm or arm.type != 'ARMATURE':
        raise ValueError('场景快照中找不到角色骨架')
    meshes = [bpy.data.objects[name] for name in metadata['meshes']]
    for obj in [arm, *meshes]:
        obj.hide_viewport = False
        obj.hide_set(False)
        obj.animation_data_clear()
    arm.data.pose_position = 'POSE'
    for bone in arm.pose.bones:
        # Muted MMD shadow/IK constraints still add dependency-graph edges.
        # This armature is an isolated library copy: remove constraints here
        # so cyclic helpers cannot participate in any shape-key evaluation.
        for constraint in list(bone.constraints):
            bone.constraints.remove(constraint)
        bone.matrix_basis.identity()
    for obj in meshes:
        keys = obj.data.shape_keys
        if keys:
            if not keys.use_relative:
                raise ValueError(obj.name + '：绝对时间形态键需先转换成相对形态键')
            keys.animation_data_clear()
            for key in keys.key_blocks:
                key.value = 0
        obj.show_only_shape_key = False
    bpy.context.scene.frame_set(metadata.get('frame',1))
    bpy.context.view_layer.update()
    return metadata, arm, meshes


def bake_bone_morphs(arm, meshes, morphs):
    disabled = [(m, m.show_viewport) for o in meshes for m in o.modifiers if m.type != 'ARMATURE']
    for mod, _ in disabled:
        mod.show_viewport = False
    try:
        for morph in morphs:
            touched = []
            try:
                for item in morph['data']:
                    bone = arm.pose.bones.get(item['bone'])
                    if bone is None:
                        raise ValueError('骨骼表情引用已删除骨骼：' + item['bone'])
                    transform = Quaternion(item['rotation']).to_matrix().to_4x4()
                    transform.translation = Vector(item['location'])
                    bone.matrix_basis = transform
                    touched.append(bone)
                bpy.context.view_layer.update()
                graph = bpy.context.evaluated_depsgraph_get()
                baked = []
                for obj in meshes:
                    if obj.data.shape_keys and morph['name'] in obj.data.shape_keys.key_blocks:
                        continue  # An authored replacement shape takes precedence.
                    evaluated = obj.evaluated_get(graph)
                    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
                    try:
                        if len(mesh.vertices) != len(obj.data.vertices):
                            raise ValueError(obj.name + '：骨骼表情求值改变了拓扑')
                        values = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
                        mesh.vertices.foreach_get('co', values)
                        baked.append((obj, values))
                    finally:
                        evaluated.to_mesh_clear()
            finally:
                for bone in touched:
                    bone.matrix_basis.identity()
                bpy.context.view_layer.update()
            for obj, values in baked:
                if not obj.data.shape_keys:
                    obj.shape_key_add(name='Basis')
                obj.shape_key_add(name=morph['name']).data.foreach_set('co', values)
    finally:
        for mod, visible in disabled:
            mod.show_viewport = visible


def evaluated_mesh(obj):
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(graph)
    temporary = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    try:
        mesh = temporary.copy()
    finally:
        evaluated.to_mesh_clear()
    return mesh


def topology(mesh):
    loops = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get('vertex_index', loops)
    counts = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get('loop_total', counts)
    trace = mesh.attributes.get('_pmx2kk_source_vertex')
    if trace is None or len(trace.data) != len(mesh.vertices):
        raise ValueError('修改器丢失顶点对应属性，无法可靠导出形态键')
    values = np.empty(len(trace.data), dtype=np.float32)
    trace.data.foreach_get('value', values)
    return len(mesh.vertices), loops, counts, values


def evaluate_shapes(obj):
    """VRM-style per-key evaluation, with topology AND provenance checks."""
    for mod in obj.modifiers:
        if mod.type == 'ARMATURE':
            mod.show_viewport = False
    trace = obj.data.attributes.get('_pmx2kk_source_vertex') or obj.data.attributes.new('_pmx2kk_source_vertex', 'FLOAT', 'POINT')
    trace.data.foreach_set('value', np.arange(len(obj.data.vertices), dtype=np.float32))
    bpy.context.view_layer.update()
    base = evaluated_mesh(obj)
    basis_topology = topology(base)
    deltas = {}
    keys = obj.data.shape_keys.key_blocks if obj.data.shape_keys else []
    for key in list(keys)[1:]:
        key.slider_max = max(1., key.slider_max)
        key.value = 1
        bpy.context.view_layer.update()
        evaluated = evaluated_mesh(obj)
        try:
            signature = topology(evaluated)
            if signature[0] != basis_topology[0] or any(not np.array_equal(a,b) for a,b in zip(signature[1:],basis_topology[1:])):
                raise ValueError(f'{obj.name} / {key.name}：修改器使表情的顶点对应或拓扑发生变化；请先处理修改器后再导出')
            positions = np.empty(len(evaluated.vertices)*3, dtype=np.float32)
            evaluated.vertices.foreach_get('co', positions)
            deltas[key.name] = positions.reshape(-1,3)
        finally:
            bpy.data.meshes.remove(evaluated)
            key.value = 0
    bpy.context.view_layer.update()
    return base, deltas


def restore_images(metadata, directory):
    images = {}
    for name, spec in metadata['images'].items():
        path = directory / spec['file']
        if sha256(path) != spec['sha256']:
            raise ValueError('快照贴图损坏：' + name)
        image = bpy.data.images.new('snapshot ' + name, *spec['size'], alpha=True, float_buffer=spec.get('is_float',False))
        image.colorspace_settings.name = spec['colorspace']
        image.alpha_mode = spec['alpha_mode']
        image.pixels.foreach_set(np.load(path, allow_pickle=False))
        images[name] = image
    return images


def prepare(directory, job, recipe):
    from core import map_bones, classify_material
    from source_semantics import eye_mapping
    from source_morphs import resolve, target_morph, semantic_groups
    from preflight import decide_parts, validate_report
    from skin_weights import repair as repair_skin_weights, part_evidence
    metadata, arm, meshes = load_library(directory)
    bake_bone_morphs(arm, meshes, metadata['semantics']['bone_morphs'])
    scale = arm.matrix_world.to_scale()
    if min(scale) <= 0 or max(scale)-min(scale) > max(scale)*1e-4:
        raise ValueError('骨架对象存在镜像或非均匀缩放；请在 Blender 中整理静止骨架后导出')
    frame = Matrix.LocRotScale(arm.matrix_world.translation, arm.matrix_world.to_quaternion(), Vector((1,1,1))).inverted()
    bone_aliases = {b['name']:b for b in metadata['semantics']['bones']}
    bones = [dict(name=b.name, original=bone_aliases.get(b.name,{}).get('original',b.name),
                  english=bone_aliases.get(b.name,{}).get('english',''), head=list(frame@arm.matrix_world@b.head_local),
                  tail=list(frame@arm.matrix_world@b.tail_local), parent=b.parent.name if b.parent else None,
                  mmd_grant=bone_aliases.get(b.name,{}).get('mmd_grant',{})) for b in arm.data.bones]
    explicit={name:target for target,name in metadata.get('bone_bindings',{}).items()}
    for b in bones:
        if b['name'] in explicit:b['binding_anchor']=explicit[b['name']]
    mapping, anchors, missing = map_bones(bones, recipe['bone_overrides'])
    _, eye_groups, _ = eye_mapping(bones)
    keys={key.name for obj in meshes if obj.data.shape_keys for key in obj.data.shape_keys.key_blocks}
    groups = semantic_groups(keys,metadata['semantics']['groups'])
    interface = read_json(Path(__file__).parent/'engine/data/kk-source-head-interface.json')
    channels = interface['face_channels']+interface['brow_channels']
    images = restore_images(metadata, directory)
    parts, rows, overrides, arrays = [], [], {}, {}
    skin_audits = []
    parents = {b['name']:b['parent'] for b in bones}
    texture_dir = job/'snapshot-textures'
    texture_dir.mkdir(parents=True, exist_ok=True)
    for source_obj in meshes:
        mesh, shapes = evaluate_shapes(source_obj)
        try:
            mesh.calc_loop_triangles()
            world = frame @ source_obj.matrix_world
            normal_matrix = world.to_3x3().inverted().transposed()
            positions = np.array([world@v.co for v in mesh.vertices])
            weights = []
            for v in mesh.vertices:
                row=[(source_obj.vertex_groups[g.group].name,float(g.weight)) for g in v.groups
                     if g.weight>1e-8 and source_obj.vertex_groups[g.group].name in parents]
                total=sum(w for _,w in row)
                weights.append([(n,w/total) for n,w in row] if total>1e-8 else [])
            weights, skin_audit = repair_skin_weights(bones, mapping, weights,
                [tuple(t.vertices) for t in mesh.loop_triangles], recipe['bone_overrides'])
            skin_audits.append(dict(object=source_obj.name, **skin_audit))
            for material_index in sorted({t.material_index for t in mesh.loop_triangles}):
                material = source_obj.data.materials[material_index]
                spec = metadata['materials'][material.name]
                triangles = [t for t in mesh.loop_triangles if t.material_index == material_index]
                original_ids = sorted({vi for t in triangles for vi in t.vertices})
                index = {vi:i for i,vi in enumerate(original_ids)}
                key = str(len(parts))
                faces = [[index[v] for v in t.vertices] for t in triangles]
                uv_layer = mesh.uv_layers.get(spec['uv_map']) if spec['uv_map'] else mesh.uv_layers.active
                if not uv_layer:
                    raise ValueError(source_obj.name+' / '+spec['name']+'：缺少有效 UV')
                new_mesh = bpy.data.meshes.new('snapshot mesh '+key)
                new_mesh.from_pydata(positions[original_ids].tolist(), [], faces)
                new_mesh.update()
                uv = new_mesh.uv_layers.new(name='UVMap')
                uv.data.foreach_set('uv', np.array([uv_layer.data[li].uv[:] for t in triangles for li in t.loops],dtype=np.float32).ravel())
                for poly in new_mesh.polygons:
                    poly.use_smooth = True
                normals = [(normal_matrix@mesh.corner_normals[li].vector).normalized() for t in triangles for li in t.loops]
                new_mesh.normals_split_custom_set(normals)
                obj = bpy.data.objects.new('pmx2kk_part_'+key, new_mesh)
                bpy.context.scene.collection.objects.link(obj)
                obj['pmx2kk_id'] = key
                for name in source_obj.vertex_groups.keys():
                    obj.vertex_groups.new(name=name)
                for i, original_id in enumerate(original_ids):
                    for name, weight in weights[original_id]:
                        obj.vertex_groups[name].add([i], weight, 'REPLACE')
                if shapes:
                    obj.shape_key_add(name='Basis')
                    transform = np.array(world)
                    for name, coords in shapes.items():
                        values = coords[original_ids]@transform[:3,:3].T+transform[:3,3]
                        obj.shape_key_add(name=name).data.foreach_set('co', values.astype(np.float32).ravel())
                mat = bpy.data.materials.new('pmx2kk_mat_'+key)
                mat.diffuse_color = tuple(spec['color'][:3])+ (spec['opacity'],)
                mat.use_nodes = True
                bs = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
                bs.inputs['Base Color'].default_value = mat.diffuse_color
                bs.inputs['Roughness'].default_value = .8
                new_mesh.materials.append(mat)
                path = ''
                if spec['image']:
                    source_image = images[spec['image']]
                    pixels = np.array(source_image.pixels[:], dtype=np.float32).reshape(-1,4)
                    image = bpy.data.images.new('export texture '+key,*source_image.size,alpha=True,float_buffer=source_image.is_float)
                    image.colorspace_settings.name=source_image.colorspace_settings.name
                    image.alpha_mode=source_image.alpha_mode
                    from texture_color import tint_pixels
                    pixels=tint_pixels(pixels,spec['color'],source_image.colorspace_settings.name,source_image.is_float)
                    if not spec.get('texture_alpha',True):pixels[:,3]=1.
                    image.pixels.foreach_set(pixels.ravel())
                    path = str(texture_dir/(key+'.png'))
                    image.filepath_raw=path; image.file_format='PNG'; image.save(); image.pack()
                    tex = mat.node_tree.nodes.new('ShaderNodeTexImage'); tex.image=image
                    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
                    mat.node_tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
                head_count=eye_count=unmapped=0; unresolved={}; max_unmapped_weight=0.
                for original_id in original_ids:
                    hw=ew=bad=total=0.
                    for name, weight in weights[original_id]:
                        if name not in parents:continue
                        total += weight
                        if name in eye_groups:ew+=weight
                        parent=name; seen=set()
                        while parent in parents and parent not in mapping and parent not in seen:
                            seen.add(parent);parent=parents[parent]
                        if parent not in mapping:bad+=weight;unresolved[name]=unresolved.get(name,0)+1
                        elif mapping[parent]=='cf_j_head':hw+=weight
                    if total<1e-8:bad=1;unresolved['无骨骼权重']=unresolved.get('无骨骼权重',0)+1
                    max_unmapped_weight=max(max_unmapped_weight,bad)
                    head_count+=hw>.8;eye_count+=ew>.01;unmapped+=bad>.01
                active=np.zeros(len(original_ids),bool)
                sk=obj.data.shape_keys
                if sk:
                    available={k.name:k for k in sk.key_blocks}; names=set()
                    for channel in channels:names.update(resolve(target_morph(channel,set(available)|set(groups)),available,groups))
                    for name in names:
                        active |= np.linalg.norm(np.array([v.co[:] for v in available[name].data])-positions[original_ids],axis=1)>1e-7
                fraction=head_count/len(original_ids);role,confidence=classify_material(spec['name'],fraction)
                rows.append(dict(id=key,name=spec['name'],object=obj.name,texture=path,texture_exists=bool(path),vertices=len(original_ids),
                                 role=role,confidence=confidence,head_fraction=fraction,unresolved_bones=unresolved,unmapped_vertices=int(unmapped),
                                 max_unmapped_weight=max_unmapped_weight,skin_weight_repair=part_evidence(skin_audit,original_ids),
                                 eye_vertices=int(eye_count),facial_morph_vertices=int(active.sum()),surface_area=float(sum(p.area for p in new_mesh.polygons)),
                                 opacity=spec['opacity'],texture_error=None,bounds=[positions[original_ids].min(0).tolist(),positions[original_ids].max(0).tolist()],
                                 source_object=source_obj.name,source_material=material.name))
                if spec['role']!='AUTO':overrides[key]=spec['role']
                arrays['positions_'+key]=positions[original_ids]
                arrays['source_indices_'+key]=np.array(original_ids,dtype=np.int32)
                arrays['normals_'+key]=np.array([v.normal[:] for v in new_mesh.vertices])
                arrays['triangles_'+key]=np.array(faces,dtype=np.int32)
                rows[-1]['source_weights']=[weights[i] for i in original_ids]
                parts.append(obj)
        finally:
            bpy.data.meshes.remove(mesh)
    write_json(job/'skin-weight-repair.json',dict(schema=1,objects=skin_audits,source_scene_modified=False))
    automation=decide_parts(rows,missing)
    available=set(groups)
    for obj in parts:
        if obj.data.shape_keys:available.update(obj.data.shape_keys.key_blocks.keys())
    for channel,bindings in metadata['expressions'].items():
        if channel not in channels:raise ValueError('未知 KK 表情通道：'+channel)
        for source_name,factor in bindings:
            if source_name not in available:raise ValueError('表情绑定引用不存在的形态键或表情组：'+source_name)
    for group in groups:resolve(group,available-set(groups),groups)
    recipe['materials']={row['id']:overrides.get(row['id'],row['role']) for row in rows}
    report=dict(bones=bones,materials=rows,bone_mapping=mapping,anchors=anchors,missing_bones=missing,identity=recipe['identity'],
                source=recipe['source'],vertices=sum(len(o.data.vertices) for o in parts),blender=bpy.app.version_string)
    automation.update(validate_report(report,recipe))
    automation['warnings'] += [dict(detail=w) for w in metadata['semantics']['warnings']]
    np.savez_compressed(job/'scene-geometry.npz',**arrays)
    source=dict(schema='pmx2kk.scene/1',geometry='scene-geometry.npz',geometry_sha256=sha256(job/'scene-geometry.npz'),
                groups=groups,physics=metadata['semantics']['physics'],expressions=metadata['expressions'],materials=[dict(id=x['id'],name=x['name'],weights=x.pop('source_weights')) for x in rows])
    write_json(job/'source.json',source)
    recipe['identity']['source_sha256']=sha256(job/'source.json')
    write_json(job/'inspect.json',report);write_json(job/'automation.json',automation);write_json(job/'recipe.json',recipe)
    (job/'PRECHECK.txt').write_text('\n'.join(['当前 Blender 场景导出预检',*[str(e) for e in automation['errors']],*[str(w) for w in automation['warnings']]]),encoding='utf-8-sig')
    if automation['errors']:
        from bone_binding import preflight_issues, BindingRequired
        binding_issues=preflight_issues(report,automation)
        if binding_issues:raise BindingRequired(binding_issues)
        raise ValueError('角色预检未通过：'+'；'.join(str(e['detail']) for e in automation['errors'])+'。可在侧栏高级选项调整材质角色 / 骨骼映射。')
    bpy.data.libraries.write(str(job/'source.blend'),set(parts),path_remap='ABSOLUTE',fake_user=True,compress=True)
    return report,automation
