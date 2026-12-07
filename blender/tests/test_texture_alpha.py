import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from texture_alpha import cutout_alpha

class TextureAlphaTests(unittest.TestCase):
 def test_sheer_panel_retains_coverage_and_rgb(self):
  original=np.array([[.9,.8,.7,131/255],[.4,.5,.6,0],[1,1,1,1]],dtype=np.float32)
  result,proof=cutout_alpha(original)
  np.testing.assert_array_equal(result,original);self.assertEqual(proof['mode'],'BLEND')
 def test_material_opacity_multiplies_texture_once(self):
  original=np.array([[1,.2,.4,.5],[1,1,1,1],[1,1,1,0]],dtype=np.float32)
  result,proof=cutout_alpha(original,.4)
  np.testing.assert_allclose(result[:,3],[.2,.4,0]);np.testing.assert_array_equal(result[:,:3],original[:,:3]);self.assertEqual(proof['mode'],'BLEND')
  self.assertEqual(original[0,3],.5)
 def test_binary_holes_keep_cutout(self):
  original=np.array([[1,1,1,0],[1,1,1,1]],dtype=np.float32)
  result,proof=cutout_alpha(original)
  np.testing.assert_array_equal(result,original);self.assertEqual(proof['mode'],'CUTOUT')
 def test_small_translucent_patch_must_not_be_ignored(self):
  image=np.ones((100,100,4),dtype=np.float32);image[0,0,3]=.25
  _,proof=cutout_alpha(image);self.assertEqual(proof['mode'],'BLEND')
 def test_invalid_alpha_fails_instead_of_silently_breaking_material(self):
  with self.assertRaises(ValueError):cutout_alpha(np.array([[1,1,1,float('nan')]]))
