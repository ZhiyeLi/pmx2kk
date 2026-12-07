import copy,sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from native_bake.opaque_coverage import opaque_pixels,blended_pixels,append_draws
from native_bake.transparency import shader_tree

class DepthCoverageTests(unittest.TestCase):
 def test_only_fully_opaque_texels_write_depth(self):
  rgba=np.array([[[12,34,56,0],[23,45,67,131],[99,88,77,254],[1,2,3,255]]],dtype=np.uint8)
  before=rgba.copy();mask=opaque_pixels(rgba)
  np.testing.assert_array_equal(mask[...,3],[[0,0,0,255]])
  np.testing.assert_array_equal(mask[...,:3],rgba[...,:3]);np.testing.assert_array_equal(rgba,before)
 def test_uniform_material_opacity_never_becomes_solid(self):
  rgba=np.full((3,4,4),255,dtype=np.uint8);rgba[...,3]=204
  self.assertFalse(opaque_pixels(rgba)[...,3].any())
 def test_two_passes_partition_coverage_without_redrawing_opaque_pixels(self):
  rgba=np.tile(np.arange(256,dtype=np.uint8),(4,1))[...,None];rgba=np.repeat(rgba,4,axis=2)
  opaque=opaque_pixels(rgba);blend=blended_pixels(rgba)
  self.assertFalse(((opaque[...,3]>0)&(blend[...,3]>0)).any())
  np.testing.assert_array_equal(opaque[...,3].astype(int)+blend[...,3],rgba[...,3])
  np.testing.assert_array_equal(blend[...,:3],rgba[...,:3])
 def test_extra_draws_reuse_geometry_and_original_slots(self):
  mesh=dict(m_SubMeshes=[dict(firstByte=0,indexCount=3),dict(firstByte=6,indexCount=6)],m_IndexBuffer=b'unchanged',m_VertexData={'data':b'positions normals weights'},m_BindPose=[1,2,3],m_Shapes=[4,5])
  renderer=dict(m_Materials=[{'m_PathID':11},{'m_PathID':12}],m_Bones=[4,5],m_RootBone=9)
  before=copy.deepcopy((mesh,renderer));mt,rt=append_draws(mesh,renderer,[(1,{'m_PathID':99})])
  self.assertEqual((mesh,renderer),before)
  for key in ('m_IndexBuffer','m_VertexData','m_BindPose','m_Shapes'):self.assertEqual(mt[key],mesh[key])
  self.assertEqual(mt['m_SubMeshes'][:2],mesh['m_SubMeshes']);self.assertEqual(mt['m_SubMeshes'][2],mesh['m_SubMeshes'][1])
  self.assertEqual(rt['m_Materials'][:2],renderer['m_Materials']);self.assertEqual(rt['m_Bones'],renderer['m_Bones'])
 def test_ambiguous_material_layout_is_rejected(self):
  with self.assertRaises(ValueError):append_draws(dict(m_SubMeshes=[{}]),dict(m_Materials=[]),[])
 def test_color_shader_never_writes_depth_or_solid_shadows(self):
  state=dict(m_Name='FORWARD',zWrite=dict(val=1.,name=''),alphaToMask=dict(val=1.,name=''))
  tree=dict(m_ParsedForm=dict(m_Name='source',m_SubShaders=[dict(m_Passes=[dict(m_State=state),dict(m_State=dict(m_Name='SHADOWCASTER'))])]))
  fixed=shader_tree(tree,'test');passes=fixed['m_ParsedForm']['m_SubShaders'][0]['m_Passes']
  self.assertEqual(len(passes),1);self.assertEqual(passes[0]['m_State']['zWrite']['val'],0.)
  self.assertEqual(passes[0]['m_State']['alphaToMask']['val'],0.);self.assertEqual(state['zWrite']['val'],1.)
