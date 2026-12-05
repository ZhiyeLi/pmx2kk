"""Blender integration check: remove helper cycles only in the export copy."""
import hashlib,json,os,sys
from pathlib import Path
import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[1]/'pmx2kk_export'
sys.path.insert(0,str(ROOT))
from scene_prepare import load_library,evaluate_shapes

out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=False)
for key in ('BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS','BLENDER_USER_EXTENSIONS'):
    assert key in os.environ and Path(os.environ[key]).resolve().is_relative_to(out.parent.resolve()), 'Use a disposable profile: '+key
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.object.armature_add()
arm=bpy.context.object;arm.name='SnapshotRig'
bpy.ops.object.mode_set(mode='EDIT')
arm.data.edit_bones[0].name='Root'
child=arm.data.edit_bones.new('Helper');child.head=(0,0,1);child.tail=(0,0,2);child.parent=arm.data.edit_bones['Root']
bpy.ops.object.mode_set(mode='OBJECT')
constraint=arm.pose.bones['Root'].constraints.new('COPY_TRANSFORMS');constraint.target=arm;constraint.subtarget='Helper'
mesh=bpy.data.meshes.new('Mesh');mesh.from_pydata([(0,0,0),(1,0,0),(0,1,0)],[],[(0,1,2)])
obj=bpy.data.objects.new('Surface',mesh);bpy.context.scene.collection.objects.link(obj)
obj.shape_key_add(name='Basis');key=obj.shape_key_add(name='blink');key.data[1].co.z=.25;key.value=.5
modifier=obj.modifiers.new('Rig','ARMATURE');modifier.object=arm
snapshot=out/'scene.blend';bpy.data.libraries.write(str(snapshot),{arm,obj})
(out/'scene.json').write_text(json.dumps(dict(armature=arm.name,meshes=[obj.name],frame=7)),encoding='utf8')
before=hashlib.sha256(snapshot.read_bytes()).hexdigest()
bpy.ops.wm.read_factory_settings(use_empty=True)
_,copy_arm,meshes=load_library(out)
assert all(not p.constraints for p in copy_arm.pose.bones)
assert bpy.context.scene.frame_current==7
assert meshes[0].data.shape_keys.key_blocks['blink'].value==0
basis,shapes=evaluate_shapes(meshes[0])
assert np.allclose(shapes['blink'][1],(1,0,.25))
assert np.allclose(basis.vertices[1].co,(1,0,0))
assert hashlib.sha256(snapshot.read_bytes()).hexdigest()==before
# Reloading the unchanged source still exposes its authored constraint/key.
with bpy.data.libraries.load(str(snapshot),link=False) as (src,dst):dst.objects=src.objects
saved_arm=next(o for o in dst.objects if o.type=='ARMATURE')
saved_mesh=next(o for o in dst.objects if o.type=='MESH')
assert len(saved_arm.pose.bones['Root'].constraints)==1
assert saved_mesh.data.shape_keys.key_blocks['blink'].value==.5
print('SCENE_CONSTRAINT_ISOLATION_PASSED',flush=True)
