import importlib.util,sys,unittest
from pathlib import Path
import numpy as np
ENGINE=Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'
sys.path.insert(0,str(ENGINE))
from eye_progression import frames
from native_bake.blend_shapes import serialize,check_frames


class ProgressiveEyes(unittest.TestCase):
    def fixture(self):
        original=np.zeros((2,3,3));original[0,0,1]=-.02
        corrected=original.copy();corrected[0,0,2]=-.012
        weights=np.array([[1.,0.],[0.,1.],[0.,0.]])
        names=['closed','neutral']
        report={'channels':[dict(channel='closed',eye='L',correction_start=.9)]}
        interface=dict(eye_max_open=.92,eye_open=[1],eye_close=[0])
        return original,corrected,weights,names,report,interface

    def test_visible_partial_blink_retains_source_depth(self):
        a,b,w,n,r,i=self.fixture();out=frames(a,b,w,n,r,i)
        first_weight,first=out['closed'][0]
        self.assertEqual(first_weight,90.)
        self.assertTrue(np.array_equal(first,a[0]*.9))
        # Unity interpolates zero -> first frame; no premature depth movement.
        self.assertAlmostEqual(first[0,2]*.5/.9,0.)
        self.assertTrue(np.array_equal(out['closed'][-1][1],b[0]))
        self.assertNotIn('neutral',out)

    def test_wink_open_channel_finishes_at_native_open_limit(self):
        a,b,w,n,r,i=self.fixture();i['eye_open']=[0];i['eye_close']=[1]
        out=frames(a,b,w,n,r,i)['closed']
        end=next(d for weight,d in out if abs(weight-92)<1e-7)
        self.assertTrue(np.allclose(end,b[0]*.92))
        self.assertAlmostEqual(out[0][0],82.8,delta=1e-5)

    def test_asymmetric_eyes_merge_knots_at_unity_precision(self):
        a,b,w,n,r,i=self.fixture()
        b[0,1,2]=-.008
        r['channels']=[dict(channel='closed',eye='L',correction_start=.975),
                       dict(channel='closed',eye='R',correction_start=.9500000000000001)]
        for opened in (False,True):
            with self.subTest(opened=opened):
                i['eye_open']=[0 if opened else 1];i['eye_close']=[1 if opened else 0]
                out=frames(a,b,w,n,r,i)['closed'];levels=np.array([weight for weight,_ in out],dtype='<f4')
                self.assertTrue(np.all(np.diff(levels)>0))
                self.assertEqual(len(out),11 if opened else 10)
                limit=.92 if opened else 1.
                # Each eye still evaluates its own gate at every merged knot.
                for weight,delta in out[:-1]:
                    t=weight/100.
                    for side,row in enumerate(r['channels']):
                        u=np.clip((t/limit-row['correction_start'])/(1-row['correction_start']),0,1)
                        expected=a[0,side]*t+(b[0,side]-a[0,side])*t*u*u*(3-2*u)
                        np.testing.assert_allclose(delta[side],expected,atol=1e-12,rtol=0)
                self.assertTrue(np.array_equal(out[-1][1],b[0]))
                mesh={'m_Shapes':{'channels':[]}}
                serialize(mesh,dict(shapes=[('closed',100.,b[0])],frames={'closed':out}))
                self.assertEqual(mesh['m_Shapes']['fullWeights'],levels.tolist())

    def test_serializer_rejects_weights_that_collapse_in_unity(self):
        delta=np.zeros((1,3))
        for weights in ([97.5,97.50000000000001,100.],[float('nan'),100.],[0.,100.],[100.,float('inf')]):
            with self.subTest(weights=weights),self.assertRaisesRegex(ValueError,'shape weights'):
                serialize({'m_Shapes':{'channels':[]}},dict(shapes=[('blink',100.,delta)],frames={'blink':[(w,delta) for w in weights]}))

    def test_unity_channel_indices_are_frame_offsets(self):
        a,b,w,n,r,i=self.fixture();progressive=frames(a,b,w,n,r,i)
        payload=dict(shapes=[('closed',100.,b[0]),('neutral',100.,b[1])],frames=progressive)
        mesh={'m_Shapes':{'channels':[]}}
        serialize(mesh,payload);s=mesh['m_Shapes'];count=len(progressive['closed'])
        self.assertEqual([x['frameIndex'] for x in s['channels']],[0,count])
        self.assertEqual([x['frameCount'] for x in s['channels']],[count,1])
        self.assertEqual(len(s['shapes']),len(s['fullWeights']))

    def test_reject_changed_endpoint(self):
        a,b,w,n,r,i=self.fixture();progressive=frames(a,b,w,n,r,i)
        progressive['closed'][-1]=(100.,a[0])
        with self.assertRaisesRegex(ValueError,'endpoint changed'):
            serialize({'m_Shapes':{'channels':[]}},dict(shapes=[('closed',100.,b[0])],frames=progressive))

    def test_game_capture_must_preserve_every_intermediate_frame(self):
        a,b,w,n,r,i=self.fixture();p={'frames':frames(a,b,w,n,r,i)}
        self.assertEqual(check_frames(p,p)['channels'],1)
        with self.assertRaisesRegex(ValueError,'通道'):
            check_frames(p,{})
        q={'frames':{'closed':[(weight,delta.copy()) for weight,delta in p['frames']['closed']]}}
        q['frames']['closed'][1][1][0,2]+=.001
        with self.assertRaisesRegex(ValueError,'被改写'):
            check_frames(p,q)
