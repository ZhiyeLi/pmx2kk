"""Small adversarial scenes for export contracts, not copies of the implementation."""
import sys,json,tempfile
from pathlib import Path
import bpy
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'pmx2kk_export')]
import pmx2kk_export as addon
from scene_prepare import evaluate_shapes
from pmx2kk_export.scene_capture import capture,material_spec
addon.register()
results=[]
def check(name,fn):
 fn();results.append(name);print('PASS',name,flush=True)

def mesh_fixture():
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.object.armature_add();arm=bpy.context.object
 bpy.ops.mesh.primitive_plane_add();obj=bpy.context.object
 obj.parent=arm;mod=obj.modifiers.new('Skin','ARMATURE');mod.object=arm
 group=obj.vertex_groups.new(name=arm.data.bones[0].name);group.add(list(range(len(obj.data.vertices))),1.,'REPLACE')
 mat=bpy.data.materials.new('Skin');mat.use_nodes=True;obj.data.materials.append(mat)
 obj.shape_key_add(name='Basis');key=obj.shape_key_add(name='Smile');key.data[0].co.z=.2
 bpy.context.view_layer.update()
 return arm,obj,key

def modifier_shape():
 arm,obj,key=mesh_fixture();mod=obj.modifiers.new('Subdivision','SUBSURF');mod.levels=1
 base,shapes=evaluate_shapes(obj)
 assert len(base.vertices)>4 and len(shapes['Smile'])==len(base.vertices)
 assert np.max(shapes['Smile'][:,2])>.01
 assert all(v.groups for v in base.vertices),'modifier lost weights'
 bpy.data.meshes.remove(base)
check('Subdivision retains shape correspondence and weights',modifier_shape)

def modifier_rejection():
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.mesh.primitive_cube_add();obj=bpy.context.object
 obj.shape_key_add(name='Basis');obj.shape_key_add(name='Wide').data[0].co.x+=1
 mod=obj.modifiers.new('Voxel topology','REMESH');mod.mode='VOXEL';mod.voxel_size=.4
 try:evaluate_shapes(obj)
 except ValueError as exc:
  assert '对应' in str(exc) or '拓扑' in str(exc);return
 raise AssertionError('topology-changing remesh accepted')
check('Unsafe remeshing is rejected',modifier_rejection)

def non_destructive_capture():
 arm,obj,key=mesh_fixture();key.value=.7;obj.select_set(False);arm.select_set(True);bpy.context.view_layer.objects.active=arm
 before=(bpy.data.filepath,key.value,[o.name for o in bpy.context.selected_objects],len(bpy.data.objects),list(obj.data.vertices[0].co),[m.show_viewport for m in obj.modifiers])
 folder=ROOT/'work/contracts/capture';capture(bpy.context,folder)
 after=(bpy.data.filepath,key.value,[o.name for o in bpy.context.selected_objects],len(bpy.data.objects),list(obj.data.vertices[0].co),[m.show_viewport for m in obj.modifiers])
 assert before==after
check('Capture preserves selection, active keys and authoring data',non_destructive_capture)

def edit_mode_rejection():
 arm,obj,key=mesh_fixture();bpy.context.view_layer.objects.active=obj;obj.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
 try:capture(bpy.context,ROOT/'work/contracts/edit')
 except ValueError as exc:
  assert '物体模式' in str(exc)
 else:raise AssertionError('edit mode must not be committed implicitly')
 finally:bpy.ops.object.mode_set(mode='OBJECT')
check('Edit mode is rejected without implicit commit',edit_mode_rejection)

def procedural_rejection():
 arm,obj,key=mesh_fixture();mat=obj.active_material;bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED');noise=mat.node_tree.nodes.new('ShaderNodeTexNoise');mat.node_tree.links.new(noise.outputs['Color'],bs.inputs['Base Color'])
 try:material_spec(mat)
 except ValueError as exc:assert '烘焙' in str(exc);return
 raise AssertionError('unsupported material silently flattened')
check('Procedural base color requests an explicit bake',procedural_rejection)

def ignored_parts():
 arm,obj,key=mesh_fixture();obj.hide_set(True)
 try:capture(bpy.context,ROOT/'work/contracts/hidden',arm)
 except ValueError:pass
 else:raise AssertionError('hidden mesh included by default')
 arm.pmx2kk_character.include_hidden=True;capture(bpy.context,ROOT/'work/contracts/hidden-enabled',arm)
check('Hidden meshes require an explicit option',ignored_parts)

def registration():
 addon.unregister();addon.register();assert hasattr(bpy.types.Object,'pmx2kk_character');addon.unregister()
check('Disable and re-enable is clean',registration)
(ROOT/'work/contracts/results.json').write_text(json.dumps(results,indent=2),encoding='utf8')
