import sys,unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]/'pmx2kk_export'
sys.path[:0]=[str(ROOT),str(ROOT/'engine')]
from texture_color import tint_pixels
from body_sections import section
from native_bake.body_color import representative_bright_skin,linear,srgb


class SurfaceColorTests(unittest.TestCase):
    def test_srgb_material_tint_matches_linear_shader_multiply(self):
        pixels=np.array([[.5,.7,.9,.3],[.01,.02,.03,0.]])
        original=pixels.copy();tint=[.75,.8,.9]
        result=tint_pixels(pixels,tint)
        np.testing.assert_allclose(linear(result[:,:3]),linear(pixels[:,:3])*tint,rtol=1e-6,atol=1e-7)
        np.testing.assert_allclose(result[:,3],pixels[:,3]);np.testing.assert_array_equal(pixels,original)
        self.assertGreater(result[0,0],.43) # encoded-space multiplication gave .375

    def test_float_and_data_images_remain_linear(self):
        pixels=np.array([[.5,.7,.9,.8]],np.float32)
        for kwargs in [dict(is_float=True),dict(colorspace='Non-Color')]:
            result=tint_pixels(pixels,[.75,.75,.75],**kwargs)
            np.testing.assert_allclose(result[:,:3],pixels[:,:3]*.75)
            np.testing.assert_array_equal(result[:,3],pixels[:,3])

    def test_bright_skin_ignores_small_white_and_blush_islands(self):
        skin=np.array([.95,.82,.75]);shadow=srgb(linear(skin)*.6)
        colors=np.vstack([np.tile(skin,(1200,1)),np.tile(shadow,(600,1)),np.ones((100,3)),np.tile([1,.45,.55],(100,1))])
        actual,proof=representative_bright_skin(colors)
        np.testing.assert_allclose(actual,skin,atol=1e-6)
        self.assertGreater(proof['skin_population'],1000)

    def test_clothing_bounds_use_outer_surface_not_nested_lining(self):
        points=[];faces=[]
        for radius in (1.,.3):
            start=len(points)
            for y in (-1,1):
                points.extend([[radius*np.cos(a),y,radius*np.sin(a)] for a in np.arange(12)*np.pi/6])
            for i in range(12):
                a=start+i;b=start+(i+1)%12;c=a+12;d=b+12
                faces.extend([[a,c,b],[b,c,d]])
        args=[np.array(points),np.array(faces),np.zeros(3),np.array([0,1,0]),np.array([1,0,0]),np.array([0,0,1])]
        skin=section(*args);clothes=section(*args,envelope=True)
        self.assertAlmostEqual(skin['width'],.6)
        self.assertAlmostEqual(clothes['width'],2.)
        self.assertEqual(clothes['containing_loops'],2)


if __name__=='__main__':unittest.main()
