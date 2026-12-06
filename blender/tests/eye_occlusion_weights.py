"""Blender BVH integration: validate actual, partially weighted iris movement."""
import sys,unittest
from pathlib import Path
import numpy as np
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from source_occlusion import correct


class OcclusionWeights(unittest.TestCase):
    def fixture(self,values):
        face=[[-2,-2,0],[2,-2,0],[2,2,0],[-2,2,0]]
        eyes=[[center+x,y,.1] for center in (-.5,.5) for x,y in [(-.15,-.1),(.15,-.1),(0,.1)]]
        vertices=np.array(face+eyes,dtype=float)
        triangles=np.array([[0,1,2],[0,2,3],[4,5,6],[7,8,9]])
        weights=np.zeros((10,2));weights[4:7,0]=values;weights[7:10,1]=values
        delta=np.zeros((2,10,3));delta[0,:4,2]=.105
        pivots=[np.array([-.5,0,0]),np.array([.5,0,0])]
        return vertices,delta,triangles,weights,pivots

    def verify(self,values):
        v,d,t,w,p=self.fixture(values);source=v.copy();before=d.copy()
        report=correct(v,d,t,w,p,['eye_face.f00_def_cl','kuti_face.f00_a_op'],{'vertical':20,'horizontal':30})
        self.assertTrue(np.array_equal(v,source));self.assertTrue(np.array_equal(d[1],before[1]))
        self.assertTrue(np.array_equal(d[0,:4],before[0,:4]))
        self.assertEqual(len(report['channels']),2)
        for side,row in enumerate(report['channels']):
            ids=np.arange(4+side*3,7+side*3);posed=v[ids]+d[0,ids]
            self.assertLessEqual(row['after'],-row['margin']+1e-7)
            self.assertGreater(row['retract'],0)
            # Independent forward LBS of the *written* corrective endpoint.
            for x in (-20,0,20):
                for y in (-30,0,30):
                    r=np.array(Matrix.Rotation(np.deg2rad(y),3,'Y')@Matrix.Rotation(np.deg2rad(x),3,'X'))
                    moved=(1-w[ids,side,None])*posed+w[ids,side,None]*((posed-p[side])@r.T+p[side])
                    self.assertLessEqual(moved[:,2].max(),.105-row['margin']+1e-7)

    def test_partial_eye_head_blend(self):self.verify([.2,.3,.25])
    def test_fully_weighted_eyes(self):self.verify([1.,1.,1.])
    def test_residual_head_weight_does_not_expand_iris_surface(self):
        v,d,t,w,p=self.fixture([1.,1.,1.])
        v=np.vstack([v,[3.,3.,.1]])
        d=np.concatenate([d,np.zeros((2,1,3))],axis=1)
        w=np.vstack([w,[.001,0]])
        report=correct(v,d,t,w,p,['eye_face.f00_def_cl','mouth'],{'vertical':20,'horizontal':30})
        self.assertEqual([r['eye_vertices'] for r in report['channels']],[3,3])
        self.assertTrue(np.array_equal(d[0,-1],np.zeros(3)))
    def test_zero_weight_eye_still_rejected(self):
        v,d,t,w,p=self.fixture([0.,0.,0.])
        with self.assertRaisesRegex(ValueError,'Too few eye vertices'):
            correct(v,d,t,w,p,['eye_face.f00_def_cl','mouth'],{'vertical':20,'horizontal':30})


if __name__=='__main__':
    result=unittest.main(argv=[sys.argv[0]],exit=False)
    if not result.result.wasSuccessful():raise AssertionError('Eye occlusion checks failed')
