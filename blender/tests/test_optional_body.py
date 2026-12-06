import copy,sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from native_bake import mesh_payload as mp
from native_bake.body_bridge import build,loops
from native_bake.body_color import sample,gradient,linear,srgb,boundary_trends

class OptionalBodyTests(unittest.TestCase):
    def test_uv_sampling_uses_unity_vertical_direction(self):
        image=np.array([[[255,0,0,255],[0,255,0,255]],[[0,0,255,255],[255,255,255,255]]],np.uint8)
        self.assertTrue(np.allclose(sample(image,[.25,.75]),[1,0,0,1]))
        self.assertTrue(np.allclose(sample(image,[.75,.25]),[1,1,1,1]))

    def test_gradient_preserves_endpoints_without_color_overshoot(self):
        a=np.array([.2,.8,.4]);b=np.array([.8,.2,.4]);t=np.linspace(0,1,100)
        result=gradient(a,b,np.array([100.,-100.,12.]),t)
        self.assertTrue(np.allclose(result[0],a));self.assertTrue(np.allclose(result[-1],b))
        self.assertTrue(np.all(result>=np.minimum(a,b)-1e-9));self.assertTrue(np.all(result<=np.maximum(a,b)+1e-9))
        self.assertTrue(np.allclose(srgb(linear(np.linspace(0,1,60))),np.linspace(0,1,60)))

    def test_disconnected_edge_does_not_invent_a_cheek_path(self):
        points=np.array([[0,0,0],[1,0,0],[0,1,0],[5,0,0],[6,0,0],[5,1,0]],float)
        slopes,paths=boundary_trends(points,np.array([[0,1,2],[3,4,5]]),np.ones((6,4)),[0],[2,4])
        self.assertTrue(paths[0]['reachable']);self.assertFalse(paths[1]['reachable']);self.assertTrue(np.all(slopes[1]==0))

    def test_body_patch_follows_end_bones_without_editing_source(self):
        base=np.array([[-1,0,-1],[1,0,-1],[1,0,1],[-1,0,1]],float)
        vertices=np.zeros(4,dtype=mp.VERTEX);vertices['v'][:,:3]=base;vertices['v'][:,3:6]=[0,0,1];vertices['weights'][:,0]=1
        body=dict(vertices=vertices,binds=np.tile(np.eye(4),(2,1,1)),triangles=[np.array([0,1,2,0,2,3])],shapes=[])
        face=copy.deepcopy(body);face['vertices']['v'][:,1]=1
        before=face['vertices'].tobytes();old_body=body['vertices'].tobytes()
        p=dict(points=base,lower=np.arange(4),top=face['vertices']['v'][:,:3].copy(),anchors=np.arange(4),cap_ids=np.full(4,-1),
               center=np.array([0,.5,0]),kept=np.array([[0,1,2]]),partial=False,removed=1)
        worlds=np.tile(np.eye(4),(2,1,1));colors=np.tile([.8,.6,.5,1.],(4,1));image=np.full((8,8,4),255,np.uint8)
        retained,patch,atlas,proof=build(body,worlds,['cf_s_neck','cf_s_head'],face,p,colors,{i:np.zeros(3) for i in range(4)},image)
        self.assertEqual(before,face['vertices'].tobytes());self.assertEqual(old_body,body['vertices'].tobytes())
        self.assertEqual(proof['head_added_faces'],0);self.assertLess(proof['top_gap'],1e-7)
        angle=.8;worlds[1,:3,:3]=[[np.cos(angle),-np.sin(angle),0],[np.sin(angle),np.cos(angle),0],[0,0,1]]
        posed=mp.points(patch,worlds);expected=(worlds[1]@np.c_[p['top'],np.ones(4)].T).T[:,:3]
        self.assertTrue(np.allclose(posed[proof['upper_indices']],expected,atol=1e-7));self.assertTrue(np.allclose(posed[proof['lower_indices']],base))
        self.assertTrue(np.allclose(sample(atlas,[0,1])[:3],colors[0,:3],atol=1/255.))

    def test_four_file_delivery_refuses_existing_companion_before_writing(self):
        import tempfile
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export'))
        from export_worker import publish_pair
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);files=[]
            for i in range(4):
                p=root/('input-%d'%i);p.write_bytes(bytes([i]));files.append(p)
            target=root/'Actor.zipmod';(root/'Actor-KKBody.png').write_bytes(b'keep')
            with self.assertRaises(ValueError):publish_pair(files,target)
            self.assertFalse(target.exists());self.assertFalse(target.with_suffix('.png').exists())
            self.assertEqual((root/'Actor-KKBody.png').read_bytes(),b'keep')
            (root/'Actor-KKBody.png').unlink();outputs=publish_pair(files,target)
            self.assertEqual([p.name for p in outputs],['Actor.zipmod','Actor.png','Actor-KKBody.zipmod','Actor-KKBody.png'])
            self.assertEqual([p.read_bytes() for p in outputs],[bytes([i]) for i in range(4)])

if __name__=='__main__':unittest.main()
