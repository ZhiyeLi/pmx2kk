"""Read the current authoring scene. Never change pose, selection, pixels or mesh data."""
import json
import math
from pathlib import Path
import bpy
import numpy as np
from .common import write_json, sha256
from .engine.deform_bones import mmd_grant


def find_armature(context):
    active = context.view_layer.objects.active
    if active:
        if active.type == 'ARMATURE':
            return active
        if active.type == 'MESH' and active.find_armature():
            return active.find_armature()
        descendants = [o for o in active.children_recursive if o.type == 'ARMATURE']
        if len(descendants) == 1:
            return descendants[0]
    arms = [o for o in context.scene.objects if o.type == 'ARMATURE' and not o.get('pmx2kk_result')]
    if len(arms) != 1:
        raise ValueError('请选择要导出的角色骨架或它的网格；当前场景有多套骨架')
    return arms[0]


def members(context, arm):
    root = arm
    while root.parent:
        root = root.parent
    related = {root, *root.children_recursive}
    meshes = [o for o in context.scene.objects if o.type == 'MESH' and o.find_armature() == arm
              and getattr(o, 'mmd_type', 'NONE') not in {'RIGID_BODY', 'JOINT'}
              and (arm.pmx2kk_character.include_hidden or o.visible_get(view_layer=context.view_layer))]
    if not meshes:
        raise ValueError('角色没有绑定到所选骨架的网格')
    return root, meshes, related | set(meshes) | {arm}


def simple_image(socket):
    if not socket.is_linked:
        return None
    node = socket.links[0].from_node
    visited = set()
    while node.type == 'REROUTE' and node not in visited:
        visited.add(node)
        if not node.inputs[0].is_linked:
            return None
        node = node.inputs[0].links[0].from_node
    if node.type != 'TEX_IMAGE' or not node.image:
        raise ValueError('基础颜色 / Alpha 使用了程序化节点；请先烘焙到一张图像纹理')
    if node.inputs['Vector'].is_linked:
        vector = node.inputs['Vector'].links[0].from_node
        if vector.type not in {'UVMAP', 'TEX_COORD'}:
            raise ValueError('贴图使用了坐标变换节点；请先将变换应用到 UV 或烘焙贴图')
        if vector.type == 'TEX_COORD' and node.inputs['Vector'].links[0].from_socket.name != 'UV':
            raise ValueError('贴图必须使用 UV 坐标')
    return node


def material_spec(mat, image_resolver=None):
    if mat is None:
        raise ValueError('存在空材质槽，请给导出面指定材质')
    nodes = mat.node_tree.nodes if mat.use_nodes and mat.node_tree else []
    output=next((n for n in nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
    surface=output.inputs['Surface'].links[0].from_node if output and output.inputs['Surface'].is_linked else None
    bs = surface if surface and surface.type=='BSDF_PRINCIPLED' else None
    node = None
    color = list(mat.diffuse_color)
    alpha = color[3]
    texture_alpha = False
    uv_map = ''
    if bs:
        node = simple_image(bs.inputs['Base Color'])
        alpha_node = simple_image(bs.inputs['Alpha'])
        if node and bs.inputs['Base Color'].links[0].from_socket.name not in {'Color','Output'}:
            raise ValueError(mat.name+'：请使用图像 Color 作为基础颜色')
        if alpha_node and bs.inputs['Alpha'].links[0].from_socket.name not in {'Alpha','Output'}:
            raise ValueError(mat.name+'：请使用图像 Alpha 通道或先烘焙透明度')
        if alpha_node and (node is None or alpha_node.image != node.image):
            raise ValueError(mat.name + '：独立 Alpha 贴图需先合并到基础贴图 Alpha 通道')
        color = list(bs.inputs['Base Color'].default_value) if not node else [1.,1.,1.,1.]
        alpha = float(bs.inputs['Alpha'].default_value) if not alpha_node else 1.
        texture_alpha = alpha_node is not None
    else:
        shader = surface if surface and surface.type=='GROUP' and surface.node_tree and surface.name=='mmd_shader' and all(k in surface.inputs for k in ('Diffuse Color','Base Tex','Base Alpha','Alpha')) else None
        if shader:
            linked=shader.inputs['Base Tex'].links
            node=linked[0].from_node if linked else None
            if node and (node.type!='TEX_IMAGE' or not node.image):raise ValueError(mat.name+'：MMD 基础纹理节点需先烘焙为图像')
            if shader.inputs.get('Base Tex Fac') and shader.inputs['Base Tex Fac'].default_value<1e-6:node=None
            if 'Diffuse Color' in shader.inputs:
                if shader.inputs['Diffuse Color'].is_linked:raise ValueError(mat.name+'：请先烘焙节点控制的 MMD 漫反射颜色')
                color = list(shader.inputs['Diffuse Color'].default_value)
            if 'Alpha' in shader.inputs:
                alpha = float(shader.inputs['Alpha'].default_value)
            if node:
                linked_alpha=shader.inputs['Base Alpha'].links
                alpha_node=linked_alpha[0].from_node if linked_alpha else None
                if alpha_node and (alpha_node!=node or linked_alpha[0].from_socket.name!='Alpha'):
                    raise ValueError(mat.name+'：请将 MMD 基础透明度烘焙到同一图像 Alpha 通道')
                texture_alpha=alpha_node is not None
                if not texture_alpha:alpha*=float(shader.inputs['Base Alpha'].default_value)
        elif mat.use_nodes:
            raise ValueError(mat.name + '：请选择 MMD 材质或 Principled BSDF 基础颜色贴图；复杂着色器需先烘焙')
    if node:
        image = node.image
        if image.source not in {'FILE', 'GENERATED'} or image.type not in {'IMAGE', 'UV_TEST'}:
            raise ValueError(mat.name + '：仅支持单张图像；请先烘焙序列、UDIM 或渲染结果')
        if node.inputs['Vector'].is_linked:
            vector = node.inputs['Vector'].links[0].from_node
            if vector.type == 'UVMAP':
                uv_map = vector.uv_map
        if image.size[0] == 0 or not image.has_data:
            image = image_resolver(image) if image_resolver else image
            if image.size[0] == 0 or not image.has_data:
                raise ValueError(mat.name + '：贴图丢失，请在 Blender 中重新定位图像')
    else:
        image = None
    original = getattr(getattr(mat, 'mmd_material', None), 'name_j', '') or mat.name
    return dict(name=original, role=getattr(mat, 'pmx2kk_role', 'AUTO'), image=image.name if image else '',
                color=color[:3] + [1.], opacity=alpha, texture_alpha=texture_alpha, uv_map=uv_map), image


def semantic_metadata(arm, root, objects):
    bones = []
    for b in arm.data.bones:
        p = arm.pose.bones[b.name]
        mmd = getattr(p, 'mmd_bone', None)
        bones.append(dict(name=b.name, original=getattr(mmd, 'name_j', '') or b.get('pmx2kk_original', b.name),
                          english=getattr(mmd, 'name_e', ''), target=b.get('pmx2kk_target', ''),
                          mmd_grant=mmd_grant(mmd)))
    model = getattr(root, 'mmd_root', None) if getattr(root,'mmd_type','')=='ROOT' else None
    if model is None and arm.get('pmx2kk_semantics'):
        saved=json.loads(arm['pmx2kk_semantics'])
        old={b['name']:b for b in saved['bones']}
        for b in bones:
            if b['name'] in old:
                b['original']=old[b['name']]['original'];b['english']=old[b['name']]['english']
                b['mmd_grant']=old[b['name']].get('mmd_grant',{})
        saved['bones']=bones
        current={b['name'] for b in bones}
        for rigid in saved['physics']['rigids']:
            if rigid['bone']>=0 and saved['physics']['bones'][rigid['bone']]['name'] not in current:
                raise ValueError('物理链引用已删除或改名的骨骼；请启用 MMD Tools 并重新关联刚体')
        saved['warnings']=list(saved.get('warnings',[]))+['MMD Tools 未启用，使用保存在角色中的表情 / 物理语义。修改物理链时请启用 MMD Tools。']
        return saved
    groups = {m.name: [(x.name, float(x.factor)) for x in m.data] for m in model.group_morphs} if model else {}
    bone_morphs = [dict(name=m.name, data=[dict(bone=d.bone, location=list(d.location), rotation=list(d.rotation)) for d in m.data]) for m in model.bone_morphs] if model else []
    names = [b['name'] for b in bones]
    rigid_objects = sorted([o for o in objects if getattr(o, 'mmd_type', '') == 'RIGID_BODY'], key=lambda o:o.name)
    rigids = []
    for obj in rigid_objects:
        r = obj.mmd_rigid
        # The legacy backend multiplies PMX radius by import_scale; the snapshot
        # is already in authoring units and uses scale=1.
        size = list(r.size)
        world_scale = max(abs(v) for v in obj.matrix_world.to_scale())
        rigids.append(dict(name=obj.name, bone=names.index(r.bone) if r.bone in names else -1,
                           mode=int(r.type), size=[float(v)*world_scale for v in size]))
    joints = []
    for obj in objects:
        if getattr(obj, 'mmd_type', '') != 'JOINT' or not obj.rigid_body_constraint:
            continue
        c = obj.rigid_body_constraint
        if c.object2 not in rigid_objects:
            continue
        joints.append(dict(src_rigid=rigid_objects.index(c.object1) if c.object1 in rigid_objects else -1,
                           dest_rigid=rigid_objects.index(c.object2),
                           minimum_rotation=[getattr(c,'limit_ang_'+a+'_lower') if getattr(c,'use_limit_ang_'+a) else -math.pi for a in 'xyz'],
                           maximum_rotation=[getattr(c,'limit_ang_'+a+'_upper') if getattr(c,'use_limit_ang_'+a) else math.pi for a in 'xyz']))
    warnings = []
    if model and (len(model.material_morphs) or len(model.uv_morphs)):
        warnings.append('材质表情和 UV 表情不转换；中性外观与顶点 / 骨骼表情参与导出。')
    if not rigids:
        warnings.append('当前角色没有 MMD 刚体链：衣装仍跟随 KK 身体，头发 / 小配饰不会自动产生独立摆动。')
    return dict(bones=bones, groups=groups, bone_morphs=bone_morphs,
                physics=dict(bones=[dict(name=n,name_e=n) for n in names], rigids=rigids, joints=joints), warnings=warnings)


def capture(context, directory, arm=None):
    """A source .blend library plus pixel sidecars, including unsaved paint edits."""
    from .texture_paths import alternative_image
    temporary=[];resolved={};relinks=[]
    def resolve(image):
        if image.name in resolved:return resolved[image.name]
        if image.source!='FILE' or image.packed_file or image.is_dirty:return image
        path=Path(bpy.path.abspath(image.filepath,library=image.library))
        candidate=alternative_image(path)
        if candidate is None:return image
        loaded=bpy.data.images.load(str(candidate),check_existing=False);temporary.append(loaded)
        loaded.colorspace_settings.name=image.colorspace_settings.name
        loaded.alpha_mode=image.alpha_mode
        if not loaded.size[0] or not loaded.has_data:raise ValueError('候选贴图无法读取：'+str(candidate))
        resolved[image.name]=loaded
        relinks.append(dict(source=str(path),resolved=str(candidate),rule='unique same-directory stem'))
        return loaded
    try:
        return _capture(context,directory,arm,image_resolver=resolve,texture_relinks=relinks)
    finally:
        for image in temporary:bpy.data.images.remove(image)


def _capture(context, directory, arm=None, *, image_resolver=None, texture_relinks=None):
    if context.mode != 'OBJECT':
        raise ValueError('请先切换到物体模式再导出；编辑中的顶点不会被擅自提交')
    arm = arm or find_armature(context)
    root, meshes, objects = members(context, arm)
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    materials = {}
    images = {}
    for obj in meshes:
        if obj.library or obj.data.library:
            raise ValueError(obj.name + '：请先将链接的角色设为本地或创建库覆盖')
        for mod in obj.modifiers:
            if mod.show_viewport and mod.type in {'CLOTH','SOFT_BODY','FLUID','NODES','MESH_CACHE','MESH_SEQUENCE_CACHE'}:
                raise ValueError(f'{obj.name} / {mod.name}：请先烘焙或应用此修改器，再检查蒙皮和形态键')
        used = {p.material_index for p in obj.data.polygons}
        for index in used:
            if index >= len(obj.data.materials):
                raise ValueError(obj.name + '：面没有有效材质')
            mat = obj.data.materials[index]
            if mat and mat.name in materials:
                continue
            spec, image = material_spec(mat,image_resolver=image_resolver)
            materials[mat.name] = spec
            if image and image.name not in images:
                pixels = np.empty(len(image.pixels), dtype=np.float32)
                image.pixels.foreach_get(pixels)
                if not np.isfinite(pixels).all():
                    raise ValueError(image.name + '：图像存在无效像素')
                filename = 'image-' + str(len(images)) + '.npy'
                np.save(directory / filename, pixels, allow_pickle=False)
                images[image.name] = dict(file=filename, size=list(image.size), colorspace=image.colorspace_settings.name, is_float=image.is_float,
                                          alpha_mode=image.alpha_mode, sha256=sha256(directory / filename))
    semantics = semantic_metadata(arm, root, objects)
    overrides = {b['name']:b.get('target','') for b in semantics['bones'] if b.get('target')}
    from .binding_ui import payload
    bone_bindings, explicit_overrides = payload(arm)
    overrides.update(explicit_overrides)
    settings = arm.pmx2kk_character
    bindings = {}
    for row in settings.expressions:
        if row.target and row.source:
            bindings.setdefault(row.target, []).append([row.source,float(row.weight)])
    metadata = dict(schema=1, armature=arm.name, meshes=[o.name for o in meshes], materials=materials, images=images,
                    texture_relinks=texture_relinks or [],
                    semantics=semantics, bone_overrides=overrides, bone_bindings=bone_bindings, expressions=bindings,
                    name=settings.display_name or getattr(getattr(root,'mmd_root',None),'name','') or arm.name,
                    source_blend=bpy.data.filepath, face_skin_match=False, optional_body=settings.optional_body,
                    simplify_large_meshes=settings.simplify_large_meshes,
                    hair_physics=settings.hair_physics, height_mode=settings.height_mode,frame=context.scene.frame_current)
    write_json(directory / 'scene.json', metadata)
    bpy.data.libraries.write(str(directory / 'scene.blend'), set(objects), path_remap='ABSOLUTE', fake_user=True, compress=True)
    return metadata
