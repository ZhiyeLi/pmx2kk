import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from native_bake.body_detail import local_field

class DetailFieldTests(unittest.TestCase):
    def solve(self,source,target,p):
        return local_field(p,source,target,np.arange(len(source)),np.sum((source-p)**2,axis=1))
    def test_large_translation_does_not_leak_into_flat_normal_axis(self):
        x,y=np.meshgrid(np.linspace(-.02,.02,8),np.linspace(-.02,.02,8));s=np.c_[x.ravel(),y.ravel(),np.zeros(x.size)]
        p=np.array([.001,.003,.005]);q,j=self.solve(s,s+[0,1.1435,0],p)
        np.testing.assert_allclose(q,p+[0,1.1435,0],atol=1e-9);np.testing.assert_allclose(j,np.eye(3),atol=1e-9)
    def test_each_model_uses_its_own_measured_scale(self):
        s=np.random.default_rng(8).normal(size=(64,3))*.02;p=np.array([.003,-.002,.001])
        for scale in (.7,1.15):
            q,j=self.solve(s,s*scale+[0,1,0],p)
            np.testing.assert_allclose(q,p*scale+[0,1,0],atol=1e-9);np.testing.assert_allclose(j,np.eye(3)*scale,atol=1e-9)
    def test_planar_patch_preserves_measured_rotation_and_normal_scale(self):
        x,y=np.meshgrid(np.linspace(-.02,.02,8),np.linspace(-.02,.02,8));s=np.c_[x.ravel(),y.ravel(),np.zeros(x.size)]
        angle=.7;c=np.cos(angle);t=np.sin(angle);rotation=np.array([[1,0,0],[0,c,-t],[0,t,c]])
        p=np.array([.001,.003,.005]);target=s@rotation.T*.8+[0,1,0]
        q,j=self.solve(s,target,p)
        np.testing.assert_allclose(q,p@rotation.T*.8+[0,1,0],atol=1e-9)
        np.testing.assert_allclose(j,.8*rotation,atol=1e-9)
    def test_nearly_planar_patch_does_not_amplify_uncertain_compression(self):
        s=np.random.default_rng(5).normal(size=(64,3))*.02;s[:,2]*=.04
        target=s*.85+[0,1,0];target[:,2]-=.8*s[:,2]
        q,j=self.solve(s,target,np.array([0,0,.003]))
        self.assertGreater(np.linalg.svd(j,compute_uv=False).min(),.5)
        self.assertLess(np.linalg.norm(q-[0,1,.003*.85]),.001)
    def test_well_sampled_anisotropic_scale_is_retained(self):
        s=np.random.default_rng(8).normal(size=(64,3))*.02;p=np.array([.003,-.002,.001]);scale=np.diag([.7,1.2,.85])
        q,j=self.solve(s,s@scale+[0,1,0],p)
        np.testing.assert_allclose(q,p@scale+[0,1,0],atol=1e-9);np.testing.assert_allclose(j,scale,atol=1e-9)
    def test_rejects_mirrored_or_exploded_fit(self):
        s=np.random.default_rng(1).normal(size=(64,3))*.02
        for factor in (-1,10):
            with self.assertRaises(ValueError):self.solve(s,s*factor,np.zeros(3))

if __name__=='__main__':unittest.main()
