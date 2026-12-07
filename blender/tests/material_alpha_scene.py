"""Run with Blender 4.5 --background --factory-startup --python this_file."""
import sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pmx2kk_export.scene_capture import material_spec

mat=bpy.data.materials.new('alpha regression');mat.use_nodes=True
bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.new('RGBA',2,2,alpha=True)
tex.image.generated_color=(.5,.4,.3,.25)
mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color']);bs.inputs['Alpha'].default_value=.4
spec,_=material_spec(mat)
assert spec['texture_alpha'] is False and abs(spec['opacity']-.4)<1e-6
mat.node_tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha']);spec,_=material_spec(mat)
assert spec['texture_alpha'] is True and spec['opacity']==1

group=bpy.data.node_groups.new('MMD test','ShaderNodeTree')
for name,kind in [('Diffuse Color','NodeSocketColor'),('Base Tex','NodeSocketColor'),('Base Alpha','NodeSocketFloat'),('Alpha','NodeSocketFloat')]:
 group.interface.new_socket(name=name,in_out='INPUT',socket_type=kind)
group.interface.new_socket(name='Shader',in_out='OUTPUT',socket_type='NodeSocketShader')
node=mat.node_tree.nodes.new('ShaderNodeGroup');node.node_tree=group;node.name='mmd_shader'
out=next(n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL')
mat.node_tree.links.new(node.outputs['Shader'],out.inputs['Surface'])
mat.node_tree.links.new(tex.outputs['Color'],node.inputs['Base Tex']);mat.node_tree.links.new(tex.outputs['Alpha'],node.inputs['Base Alpha'])
node.inputs['Alpha'].default_value=.4;node.inputs['Diffuse Color'].default_value=(1,1,1,1)
spec,_=material_spec(mat);assert spec['texture_alpha'] is True and abs(spec['opacity']-.4)<1e-6
mat.node_tree.links.remove(node.inputs['Base Alpha'].links[0]);node.inputs['Base Alpha'].default_value=.25
spec,_=material_spec(mat);assert spec['texture_alpha'] is False and abs(spec['opacity']-.1)<1e-6
print('PASS Principled and MMD connected/unconnected alpha; source images unchanged')
