import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from native_bake.body_detail import match_shared_vertices

class BodyShaderSeamTests(unittest.TestCase):
    def test_overlay_boundary_keeps_both_copies_of_the_same_point(self):
        source=np.array([[0.,0,0],[0,0,0],[1,0,0],[0,1,0]])
        uv=np.array([[.2,.3],[.2,.3],[.4,.3],[.2,.5]])
        auxiliary=np.array([[0.,0],[.6,1.2],[.7,1.1],[0,0]])
        order=np.array([1,0,3,2])
        got,exact,proof=match_shared_vertices(source[order],source,uv[order],uv,[(auxiliary[order],auxiliary)])
        np.testing.assert_array_equal(got,order)
        self.assertTrue(exact.all());self.assertEqual(proof['shader_uv_disambiguated_vertices'],2)
        np.testing.assert_array_equal(auxiliary[got],auxiliary[order])

    def test_secondary_uv_must_not_select_a_different_surface_point(self):
        source=np.array([[0.,0,0],[.00001,0,0]])
        uv=np.zeros((2,2));aux=np.array([[0.,0],[.5,.5]])
        got,exact,_=match_shared_vertices(source[:1],source,uv[:1],uv,[(aux[1:],aux)])
        self.assertEqual(got[0],0);self.assertTrue(exact[0])

    def test_primary_uv_is_preserved_even_if_secondary_uv_differs(self):
        source=np.zeros((2,3));uv=np.array([[.1,.2],[.6,.7]]);aux=uv[::-1]
        got,_,_=match_shared_vertices(source[:1],source,uv[:1],uv,[(aux[1:],aux)])
        self.assertEqual(got[0],0)

    def test_third_uv_channel_and_more_than_eight_coincident_vertices(self):
        source=np.zeros((12,3));uv=np.zeros((12,2));uv1=uv.copy();uv2=np.arange(24).reshape(12,2)/24
        order=np.arange(12)[::-1]
        got,_,_=match_shared_vertices(source,source,uv,uv,[(uv1,uv1),(uv2[order],uv2)])
        np.testing.assert_array_equal(got,order)

    def test_novel_detail_points_remain_novel(self):
        got,exact,_=match_shared_vertices(np.array([[0.,0,.001]]),np.zeros((1,3)),np.zeros((1,2)),np.zeros((1,2)))
        self.assertFalse(exact[0]);self.assertEqual(got[0],0)

if __name__=='__main__':unittest.main()
