"""Run in Blender 4.5 with factory settings."""
import sys
from pathlib import Path
import bpy,addon_utils
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(root/'pmx2kk_export/engine')]
addon_utils.enable('pmx2kk_export',default_set=True)
from convert import mesh_limit
bpy.ops.object.armature_add()
arm=bpy.context.object
settings=arm.pmx2kk_character
assert not settings.simplify_large_meshes
bpy.ops.mesh.primitive_grid_add(x_subdivisions=250,y_subdivisions=250)
obj=bpy.context.object
obj.name='pmx2kk_outfit'
before=len(obj.data.vertices)
assert before>60000
for i in range(5):
    obj.vertex_groups.new(name=str(i)).add(list(range(before)),.2,'REPLACE')
obj.modifiers.new('rig','ARMATURE').object=arm
def run():
    return mesh_limit(obj,dict(settings=dict(simplify_large_meshes=settings.simplify_large_meshes)))
try:run()
except ValueError as exc:assert '按 N' in str(exc) and '允许简化超大网格' in str(exc)
else:raise AssertionError('unexpected automatic simplification')
assert len(obj.data.vertices)==before
settings.simplify_large_meshes=True
result=run()
assert result['simplified'] and 0<result['after']<=55000
assert obj.modifiers['rig'].object==arm
assert all(len(v.groups)==4 and abs(sum(g.weight for g in v.groups)-1)<1e-5 for v in obj.data.vertices)
assert not run()['simplified']
print('MESH_OK',result)
