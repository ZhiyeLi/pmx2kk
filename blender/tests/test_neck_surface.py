import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from native_bake.neck_surface import cylindrical_loft,interpolate_normals,EdgeColors,unit
from native_bake.body_color import srgb


class NeckSurfaceTests(unittest.TestCase):
    def test_cubic_loft_matches_positions_and_boundary_tangent_planes(self):
        angle=np.linspace(0,2*np.pi,17);a=np.c_[np.cos(angle),np.zeros(17),np.sin(angle)];b=a*.8;b[:,1]=1
        na=unit(a+[0,.3,0]);nb=unit(a-[0,.25,0]);ca=np.array([0.,0,0]);cb=np.array([0.,1,0])
        loft=lambda t:cylindrical_loft(a,b,na,nb,ca,cb,t)
        np.testing.assert_allclose(loft(0),a,atol=1e-8)
        np.testing.assert_allclose(loft(1),b,atol=1e-8)
        eps=1e-6
        da=(loft(eps)-a)/eps;db=(b-loft(1-eps))/eps
        self.assertLess(float(abs((da*na).sum(1)).max()),1e-5)
        self.assertLess(float(abs((db*nb).sum(1)).max()),1e-5)
        for t in np.linspace(0,1,33):self.assertGreater(np.linalg.norm(loft(t)[:,[0,2]],axis=1).min(),.1)

    def test_unit_normals_are_continuous_even_for_opposed_endpoints(self):
        t=np.linspace(0,1,101);a=np.tile([1.,0,0],(101,1));b=-a
        normals=interpolate_normals(a,b,t)
        np.testing.assert_allclose(np.linalg.norm(normals,axis=1),1,atol=1e-9)
        np.testing.assert_allclose(normals[0],a[0],atol=1e-9)
        np.testing.assert_allclose(normals[-1],b[-1],atol=1e-9)
        self.assertGreater(float(np.sum(normals[:-1]*normals[1:],axis=1).min()),.999)

    def test_edge_midpoint_samples_texture_instead_of_averaging_end_colors(self):
        # The middle texel differs from both end texels. Vertex color interpolation
        # alone would miss it, although all three lie on the same UV edge.
        vertices=np.zeros((3,8));vertices[:,:3]=[[0,0,0],[1,0,0],[.5,1,0]]
        vertices[:,6:8]=[[1/6,.5],[5/6,.5],[.5,1]]
        texture=np.array([[[40,40,40,255],[220,180,160,255],[40,40,40,255]]],np.uint8)
        sampler=EdgeColors(vertices,[(np.array([[0,1,2]]),texture)],np.array([0,1,2]),np.array([0,.4,.7,1]),np.full((3,3),40/255))
        np.testing.assert_allclose(srgb(sampler(np.array([.2])))[0],texture[0,1,:3]/255,atol=1e-6)
        self.assertEqual(sampler.missing,[])


if __name__=='__main__':unittest.main()
