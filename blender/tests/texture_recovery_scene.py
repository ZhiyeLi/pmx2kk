"""Blender integration: recover snapshot pixels without changing authoring data."""
import sys,tempfile,json
from pathlib import Path
import bpy,addon_utils
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
addon_utils.enable('pmx2kk_export',default_set=True)
from pmx2kk_export.scene_capture import capture

bpy.ops.object.armature_add();arm=bpy.context.object
bpy.ops.mesh.primitive_cube_add();obj=bpy.context.object
mod=obj.modifiers.new('skin','ARMATURE');mod.object=arm
obj.vertex_groups.new(name=arm.data.bones[0].name).add(list(range(len(obj.data.vertices))),1,'REPLACE')
mat=bpy.data.materials.new('missing texture');mat.use_nodes=True;obj.data.materials.append(mat)
bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder);disk=root/'sample.tga'
    image=bpy.data.images.new('test pixels',2,2,alpha=True)
    image.pixels[:]=[.2,.4,.6,1.]*4;image.filepath_raw=str(disk);image.file_format='TARGA';image.save()
    bpy.data.images.remove(image)
    missing=bpy.data.images.load(str(disk));missing.filepath=str(root/'sample.png');missing.reload()
    tex.image=missing;mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    names=set(bpy.data.images);path=missing.filepath
    def check_unchanged():
        assert set(bpy.data.images)==names and tex.image==missing and missing.filepath==path
        assert not (root/'sample.png').exists()
    result=capture(bpy.context,root/'snapshot',arm)
    assert len(result['texture_relinks'])==1
    row=next(iter(result['images'].values()));pixels=np.load(root/'snapshot'/row['file'])
    assert tuple(row['size'])==(2,2) and pixels.size==16 and np.isfinite(pixels).all()
    assert pixels.reshape(-1,4)[:,3].min()==1
    check_unchanged()
    # A later capture error must also dispose the temporary image.
    other=mat.copy();other.name='bad second material';obj.data.materials.append(other)
    obj.data.polygons[0].material_index=1
    other.node_tree.nodes.clear()
    try:capture(bpy.context,root/'bad',arm)
    except ValueError:pass
    else:raise AssertionError('Invalid material accepted')
    check_unchanged()
print('TEXTURE_RECOVERY_SCENE_PASSED')
