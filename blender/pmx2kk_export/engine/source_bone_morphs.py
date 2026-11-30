"""Bake imported facial bone morphs into source-copy vertex keys before part splitting."""
import bpy,numpy as np
from mathutils import Quaternion

def bake(arm,meshes,root):
 if root is None or not hasattr(root,'mmd_root'):return []
 evidence=[]
 for morph in root.mmd_root.bone_morphs:
  changed=[]
  for item in morph.data:
   bone=arm.pose.bones.get(item.bone)
   if bone is None:raise ValueError('Bone morph references absent bone: '+item.bone)
   transform=Quaternion(*item.rotation.to_axis_angle()).to_matrix().to_4x4();transform.translation=item.location;bone.matrix_basis=transform;changed.append(bone)
  bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get();baked=[]
  for obj in meshes:
   evaluation=obj.evaluated_get(deps);mesh=evaluation.to_mesh()
   try:
    if len(mesh.vertices)!=len(obj.data.vertices):raise ValueError('Bone morph baking changed source topology')
    q=np.array([v.co[:] for v in mesh.vertices]);baked.append((obj,q))
   finally:evaluation.to_mesh_clear()
  for bone in changed:bone.matrix_basis.identity()
  bpy.context.view_layer.update();maximum=0.
  for obj,q in baked:
   if obj.data.shape_keys is None:obj.shape_key_add(name='Basis')
   if morph.name in obj.data.shape_keys.key_blocks:raise ValueError('Ambiguous bone/vertex morph name: '+morph.name)
   key=obj.shape_key_add(name=morph.name);key.data.foreach_set('co',q.astype(np.float32).ravel());basis=np.array([v.co[:] for v in obj.data.shape_keys.key_blocks[0].data]);maximum=max(maximum,float(np.linalg.norm(q-basis,axis=1).max()))
  evidence.append(dict(name=morph.name,english=morph.name_e,category=morph.category,bones=[x.bone for x in morph.data],maximum_displacement=maximum,method='mmd_tools converted bone offsets / evaluated armature in neutral pose / source-copy shape key'))
 return evidence
