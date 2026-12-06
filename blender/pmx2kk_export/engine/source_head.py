"""Preserve the current PMX head and bind its authored expressions to original KK.

No character measurements are cached: vertices, UVs, eye weights and morphs are
read from this job. Only the verified target KK interface and rest rig are shared.
"""
from pathlib import Path
import difflib,re
import bpy,numpy as np
from mathutils import Matrix,Vector
from core import read_json,write_json,fingerprint
from auto_fit import environment
from face_rig import read_rig
from source_morphs import load_groups,resolve,target_morph,canonical,morph_plan

INTERFACE=Path(__file__).parent/'data/kk-source-head-interface.json'
U=np.array([[-1.,0,0],[0,0,1.],[0,-1.,0]])

def _eye_groups(report):
    from source_semantics import eye_mapping
    roots,groups,issues=eye_mapping(report['bones'])
    if issues:raise ValueError('; '.join(issues))
    return groups

def _texture(spec,material,path):
    from assets import resolve_texture
    resolved,repair=resolve_texture(spec.get('texture',''))
    if resolved:
        image=bpy.data.images.load(resolved,check_existing=False);_=image.pixels[0]
    else:
        image=bpy.data.images.new('source head solid',4,4);image.generated_color=tuple(material.diffuse_color)
    opacity=spec.get('opacity',1.)
    if resolved and opacity<1.:
        pixels=np.array(image.pixels[:],dtype=np.float32);pixels[3::4]*=opacity;image.pixels.foreach_set(pixels)
    image.filepath_raw=str(path);image.file_format='PNG';image.save()
    return image,repair


def prepare(parts,recipe,head,job):
    """Return a source head object, its export rig, and an auditable fit report."""
    from convert import export
    from facefit import implementation_signature,recipe_signature
    report=read_json(job/'inspect.json');interface=read_json(INTERFACE)
    names=interface['face_channels']+interface['brow_channels']
    env,envpath=environment(recipe);rig_names,_,_,rig_world=read_rig(Path(env['face_rig'])/'base.rig')
    from source_skin import Skin
    skin=Skin(head,report)
    binds={};eyes={};eye_modifiers=[]
    eye_groups=_eye_groups(report);linear=np.array(head['linear']);offset=np.array(head['offset'])
    from source_semantics import eye_mapping
    eye_roots,_,_=eye_mapping(report['bones'])
    for side in ['L','R']:
        # Bind the rest eye transform, not a gaze sampled from an animated pose.
        bone_name='cf_J_Eye_tx_'+side;world=rig_world[rig_names.index(bone_name)].copy()
        source_bones=[b for b in report['bones'] if b['name']==eye_roots[['L','R'].index(side)]]
        if len(source_bones)!=1:raise ValueError('需要唯一的源眼骨枢轴：'+side)
        source_pivot=U@(linear@np.array(source_bones[0]['head'])+offset)
        parent=rig_world[rig_names.index('cf_J_Eye_txdam_'+side)]
        delta=np.linalg.solve(parent[:3,:3],source_pivot-world[:3,3])
        eye_modifiers.append(dict(bone=bone_name,position=delta.tolist()));world[:3,3]=source_pivot
        binds['EyeTarget'+side]=np.linalg.inv(world).tolist();eyes[side]=U.T@world[:3,3]
    groups=load_groups(recipe['source'],Path(recipe['mmd'])/'core/pmx/__init__.py')
    eye_groups=_eye_groups(report);linear=np.array(head['linear']);offset=np.array(head['offset'])
    objects=[o for key,o in parts.items() if recipe['materials'][key] in ['FACE','IRIS','FACE_DETAIL']]
    objects.sort(key=lambda o:(recipe['materials'][str(o['pmx2kk_id'])]!='FACE',int(o['pmx2kk_id'])))
    if not objects:raise ValueError('保形模式需要已分类的 PMX 脸部网格')
    texdir=job/'source-head-textures';texdir.mkdir(exist_ok=True)
    vertices=[];uv=[];normals=[];faces=[];weights=[];deltas=[];materials=[];poly_mats=[];evidence=[]
    for part,o in enumerate(objects):
        mid=str(o['pmx2kk_id']);mesh=o.data;mesh.calc_loop_triangles()
        if not mesh.uv_layers.active:raise ValueError('保形模式需要源脸 UV：'+mid)
        source=np.array([v.co[:] for v in mesh.vertices]);world=np.array(o.matrix_world)
        q=(source@world[:3,:3].T+world[:3,3])@linear.T+offset
        normal_matrix=np.linalg.inv(linear@world[:3,:3]).T
        split={};local=[];part_uv=[];part_normals=[];original=[];tri=[];base=len(vertices)
        for t in mesh.loop_triangles:
            ids=[]
            for vi,li in zip(t.vertices,t.loops):
                tex=tuple(mesh.uv_layers.active.data[li].uv);normal=np.array(mesh.corner_normals[li].vector)@normal_matrix.T;normal/=max(np.linalg.norm(normal),1e-20)
                item=(vi,round(tex[0],7),round(tex[1],7),*(round(float(x),6) for x in normal))
                if item not in split:split[item]=len(local);local.append(q[vi]);part_uv.append(tex);part_normals.append(normal);original.append(vi)
                ids.append(split[item])
            tri.append(ids)
        original=np.array(original);skin.add(o,world,original,eye_groups);sk=mesh.shape_keys.key_blocks if mesh.shape_keys else [];available={k.name:k for k in sk};basis=np.array([v.co[:] for v in sk[0].data]) if sk else source
        mapped={};semantics={};part_delta=[]
        for name in names:
            expanded,semantic=morph_plan(name,available,groups);mapped[name]=expanded;semantics[name]=semantic
            delta=sum(((np.array([v.co[:] for v in available[k].data])-basis)*factor for k,factor in expanded.items()),np.zeros_like(basis))@world[:3,:3].T@linear.T
            if name.startswith('mayuge.'):
                token=name.split('.')[-1][7:].rsplit('_',1)[0]
                if token.endswith('L'):delta[q[:,0]<0]=0
                if token.endswith('R'):delta[q[:,0]>0]=0
            part_delta.append(delta[original])
        w=np.zeros((len(source),2))
        for v in mesh.vertices:
            for g in v.groups:
                side=eye_groups.get(o.vertex_groups[g.group].name)
                if side is not None:w[v.index,side]+=g.weight
        if np.any(w.sum(1)>1.0001):raise ValueError('源眼球蒙皮权重不合法：'+mid)
        spec=next(m for m in report['materials'] if m['id']==mid);texture=texdir/(mid+'.png');image,repair=_texture(spec,o.data.materials[0],texture)
        mat=bpy.data.materials.new('pmx2kk_src_'+mid);mat.use_nodes=True;node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=image;shader=mat.node_tree.nodes.get('Principled BSDF');shader.inputs['Roughness'].default_value=1.;mat.node_tree.links.new(node.outputs['Color'],shader.inputs['Base Color']);mat.node_tree.links.new(node.outputs['Alpha'],shader.inputs['Alpha'])
        vertices.extend(local);uv.extend(part_uv);normals.extend(part_normals);faces.extend((np.array(tri)+base).tolist());poly_mats.extend([part]*len(tri));weights.extend(w[original]);deltas.append(np.array(part_delta));materials.append(dict(name=mat.name,path=str(texture)))
        evidence.append(dict(id=mid,role=recipe['materials'][mid],vertices=len(local),shape_map=mapped,shape_semantics=semantics,texture_resolution=repair,eye_weighted_vertices=int((w[original].sum(1)>0).sum())))
    vertices=np.array(vertices);uv=np.array(uv);weights=np.array(weights);deltas=np.concatenate(deltas,axis=1)
    from source_tongue import transfer
    from source_mouth import complete
    unity_expression=deltas@U.T;mouth=complete(vertices@U.T,unity_expression,evidence,names,env['native_mouth']);write_json(job/'source-mouth.json',mouth)
    tongue=transfer(vertices@U.T,unity_expression,evidence,{m['id']:m for m in report['materials']},names,env['native_mouth']);deltas=unity_expression@U
    write_json(job/'source-tongue.json',tongue)
    if len(vertices)>64997:raise ValueError('源头模超过原版 KK 单网格顶点上限，需先简化源副本')
    if np.linalg.norm(deltas[0],axis=1).max()<.001:raise ValueError('未识别到有效源眨眼；请补齐 PMX 眨眼或组合表情')
    if np.linalg.norm(deltas[29],axis=1).max()<.001:raise ValueError('未识别到有效源张嘴表情（あ）')
    if not np.any(weights[:,0]) or not np.any(weights[:,1]):raise ValueError('未识别到左右眼球蒙皮；请核对 PMX 眼骨命名')
    # Preserve neutral/source endpoints for independent post-build runtime audit.
    np.savez_compressed(job/'source-head-reference.npz',vertices=vertices@U.T,triangles=np.array(faces)[:,::-1],deltas=deltas@U.T,eye_weights=weights,uv=uv)
    # Keep the complete authored head/neck in the common head frame. Inverse
    # skinning below compensates the rig without moving source neck vertices.
    from source_occlusion import correct
    authored_deltas=deltas.copy()
    unity_deltas=deltas@U.T
    pivots=[U@eyes[side] for side in ['L','R']]
    occlusion=correct(vertices@U.T,unity_deltas,np.array(faces)[:,::-1],weights,pivots,names,interface['gaze_test_envelope_degrees'])
    deltas=unity_deltas@U
    np.savez_compressed(job/'source-head-adapted.npz',vertices=vertices@U.T,deltas=unity_deltas,eye_weights=weights)
    write_json(job/'source-head-occlusion.json',occlusion)
    _,authored_deltas,_=skin.prebind(vertices,authored_deltas,normals)
    vertices,deltas,normals=skin.prebind(vertices,deltas,normals)
    binds.update({k:v.tolist() for k,v in skin.binds.items()})
    # Slot zero is owned and replaced by KK skin customization. Give it an
    # internal, tiny triangle; all visible source parts retain their materials.
    # This is intentionally below the visible source geometry audit above.
    center=(vertices.min(0)+vertices.max(0))*.5
    dummy=center+np.array([[0.,0,0],[1e-5,0,0],[0,0,1e-5]])
    vertices=np.concatenate([dummy,vertices]);uv=np.concatenate([np.zeros((3,2)),uv])
    normals=[(0.,-1.,0.)]*3+normals;weights=np.concatenate([np.zeros((3,2)),weights])
    deltas=np.concatenate([np.zeros((len(names),3,3)),deltas],axis=1)
    authored_deltas=np.concatenate([np.zeros((len(names),3,3)),authored_deltas],axis=1)
    faces=[[0,1,2]]+(np.array(faces)+3).tolist();poly_mats=[0]+[m+1 for m in poly_mats]
    placeholder=bpy.data.materials.new('pmx2kk_native_face_slot')
    materials.insert(0,dict(name=placeholder.name,path=materials[0]['path']))
    biases=[0.,0.]
    for op,cl in set(zip(interface['eye_open'],interface['eye_close'])):
        if op!=cl:deltas[op]=(deltas[op]-(1-interface['eye_max_open'])*authored_deltas[cl])/interface['eye_max_open']
    original=authored_deltas.copy()
    for op,cl in set(zip(interface['eye_open'],interface['eye_close'])):
        if op!=cl:authored_deltas[op]=(original[op]-(1-interface['eye_max_open'])*original[cl])/interface['eye_max_open']
    from eye_progression import frames as eye_frames
    progressive=eye_frames(authored_deltas@U.T,deltas@U.T,weights,names,occlusion,interface)
    frame_arrays={}
    for index,name in enumerate(names):
        if name in progressive:
            frame_arrays['weights_'+str(index)]=[w for w,d in progressive[name]]
            frame_arrays['deltas_'+str(index)]=np.asarray([d for w,d in progressive[name]],dtype='<f4')
    np.savez_compressed(job/'source-eye-frames.npz',**frame_arrays)
    from source_shapes import write as write_shapes
    write_shapes(job/'source-head-shapes.bin',vertices@U.T,deltas@U.T,uv,[3]+[p['vertices'] for p in evidence])
    armdata=bpy.data.armatures.new('PMX source face rig');arm=bpy.data.objects.new('PMX source face rig',armdata);bpy.context.collection.objects.link(arm);bpy.ops.object.select_all(action='DESELECT');arm.select_set(True);bpy.context.view_layer.objects.active=arm;bpy.ops.object.mode_set(mode='EDIT')
    root=armdata.edit_bones.new('cf_J_N_FaceRoot');root.head=(0,0,0);root.tail=(0,0,.1)
    for side in ['L','R']:
        bone=armdata.edit_bones.new('EyeTarget'+side);bone.head=eyes[side];bone.tail=bone.head+Vector((0,0,.03));bone.parent=root
    for name in skin.binds:
        bone=armdata.edit_bones.new(name);bone.head=(0,0,0);bone.tail=(0,0,.03);bone.parent=root
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh=bpy.data.meshes.new('Preserved PMX head');mesh.from_pydata(vertices.tolist(),[],faces);mesh.update();obj=bpy.data.objects.new('cf_O_face_source',mesh);bpy.context.collection.objects.link(obj)
    for mat in materials:mesh.materials.append(bpy.data.materials[mat['name']])
    for polygon,mid in zip(mesh.polygons,poly_mats):polygon.material_index=mid;polygon.use_smooth=True
    tex=mesh.uv_layers.new(name='UVMap')
    for loop in mesh.loops:tex.data[loop.index].uv=uv[loop.vertex_index]
    mesh.normals_split_custom_set_from_vertices(normals)
    obj.shape_key_add(name='Basis')
    for i,name in enumerate(names):obj.shape_key_add(name='p%03d_0'%i).data.foreach_set('co',(vertices+deltas[i]).astype(np.float32).ravel())
    rows=[{'cf_J_N_FaceRoot':1.}]*3+skin.rows
    vg={name:obj.vertex_groups.new(name=name) for name in sorted(set(k for row in rows for k in row))}
    for i,row in enumerate(rows):
        for name,value in row.items():
            if value>1e-7:vg[name].add([i],float(value),'REPLACE')
    obj.parent=arm;obj.matrix_world=Matrix.Identity(4);modifier=obj.modifiers.new('Source face / native gaze','ARMATURE');modifier.object=arm
    # Bake the axis basis into neutral and shape geometry for FBX consumers.
    # The KK backend uses the explicit indexed payload above and validates it
    # against this mesh. Native bone bind poses are supplied below
    # through source-head-build.json, independently of the FBX armature.
    export(obj,arm,job/'face.fbx',bake_space_transform=True)
    for name,matrix in skin.matrices.items():arm.pose.bones[name].matrix=Matrix(matrix)@arm.pose.bones[name].bone.matrix_local
    write_json(job/'source-head-color.json',[])
    data=dict(schema=1,method='authored PMX geometry and morphs / native KK FaceBlendShape',materials=materials,shapes=names,binds=binds,vertices=len(vertices),eye_max_open=interface['eye_max_open'],parts=evidence,source_sha256=recipe['identity']['source_sha256'],interface_sha256=fingerprint(INTERFACE),calibration=str(envpath),normalization=head['report'],body_changed=False,eye_abmx_modifiers=eye_modifiers,iris_depth_bias=biases,internal_placeholder_vertices=3,occlusion=occlusion,tongue=tongue,mouth=mouth,skin=skin.evidence(),neck_rest_adjustment_max=0.,head_preservation='SOURCE_HEAD_UNMODIFIED',neck_patch_vertices=0,texture_gradient=False)
    write_json(job/'source-head-build.json',data)
    write_json(job/'auto-face.json',dict(mode='SOURCE',implementation_sha256=implementation_signature('SOURCE'),recipe_sha256=recipe_signature(recipe),method=data['method'],source_sha256=recipe['identity']['source_sha256'],target_sha256=fingerprint(job/'face-target.json'),environment=str(envpath),face=[.5]*52,extra=[],abmx_modifiers=eye_modifiers,landmark_evidence=dict(source_eye_pivots='current PMX eye bones transformed by the shared head normalization'),before_rmse=None,predicted_rmse=None))
    return obj,arm,data

