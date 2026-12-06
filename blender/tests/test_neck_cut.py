import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from native_bake import mesh_payload as mp
from native_bake.body_bridge import loops,signed_area_xz
from native_bake.neck_cut import clip
from native_bake.neck_layers import color_layer,transition_shader_tree


class NeckCutTests(unittest.TestCase):
    def test_cut_is_closed_level_and_preserves_skin_attributes(self):
        bottom=np.array([[-1,0,-1],[1,0,-1],[1,0,1],[-1,0,1]],float)
        points=np.r_[bottom,bottom+[0,1,0]];vertices=np.zeros(8,dtype=mp.VERTEX)
        vertices['v'][:,:3]=points;vertices['v'][:,3:6]=[1,0,0];vertices['v'][:,6:8]=points[:,[0,1]]
        vertices['weights'][:,0]=1;vertices['ids'][4:,0]=1
        tris=np.array([[i,(i+1)%4,i+4] for i in range(4)]+[[(i+1)%4,(i+1)%4+4,i+4] for i in range(4)]+[[4,5,6],[4,6,7],[0,3,2],[0,2,1]])
        colors=np.c_[np.zeros((8,3)),np.ones(8)];uv2=points[:,[0,1]]
        body=dict(vertices=vertices,binds=np.tile(np.eye(4),(2,1,1)),triangles=[tris.ravel()],shapes=[],aux=dict(colors=colors,uv1=uv2))
        before=vertices.tobytes();cut,world,kept=clip(body,np.tile(np.eye(4),(2,1,1)),points,tris,set(range(10)),.4)
        boundary=loops(world,kept);self.assertEqual(len(boundary),1)
        np.testing.assert_allclose(world[boundary[0],1],.4)
        self.assertEqual(cut['vertices'][:8].tobytes(),before)
        self.assertEqual(len(cut['aux']['colors']),len(cut['vertices']))
        np.testing.assert_allclose(cut['aux']['uv1'][8:,1],.4)
        np.testing.assert_allclose(cut['vertices']['weights'].sum(1),1)
        np.testing.assert_allclose(mp.points(cut,np.tile(np.eye(4),(2,1,1))),world,atol=1e-7)

    def test_winding_does_not_depend_on_a_point_inside_the_ring(self):
        ring=np.array([[3,0,3],[4,0,3],[4,0,4],[3,0,4]],float)
        self.assertGreater(signed_area_xz(ring),0)
        self.assertLess(signed_area_xz(ring[::-1]),0)

    def test_color_layer_preserves_rgb_and_has_smooth_alpha_endpoints(self):
        atlas=np.full((128,16,4),173,np.uint8);layer=color_layer(atlas)
        np.testing.assert_array_equal(layer[:,:,:3],atlas[:,:,:3])
        self.assertTrue(np.all(layer[0,:,3]==255));self.assertTrue(np.all(layer[-1,:,3]==0))
        self.assertTrue(np.all(np.diff(layer[:,0,3].astype(int))<=0))
        self.assertEqual(int(layer[-2,0,3]),0)

    def test_color_layer_uses_scene_depth_instead_of_canvas_depth(self):
        field=lambda x,n='<noninit>':dict(val=x,name=n)
        state=dict(rtBlend0={k:field(0) for k in ('srcBlend','destBlend','srcBlendAlpha','destBlendAlpha')},zTest=field(0,'unity_GUIZTestMode'),zWrite=field(1),culling=field(0),offsetFactor=field(0),offsetUnits=field(0),m_Tags=dict(tags=[]))
        source=dict(m_ParsedForm=dict(m_Name='UI/Default',m_PropInfo=dict(m_Props=[dict(m_Name='_Color')]),m_SubShaders=[dict(m_Tags=dict(tags=[]),m_Passes=[dict(m_State=state)])]))
        result=transition_shader_tree(source,'Test');s=result['m_ParsedForm']['m_SubShaders'][0]['m_Passes'][0]['m_State']
        self.assertEqual(s['zTest'],field(4));self.assertEqual(s['zWrite']['val'],0)
        self.assertEqual(s['rtBlend0']['srcBlend']['val'],5);self.assertEqual(s['rtBlend0']['destBlend']['val'],10)
        self.assertEqual(source['m_ParsedForm']['m_Name'],'UI/Default')
        props={p['m_Name']:p for p in result['m_ParsedForm']['m_PropInfo']['m_Props']}
        self.assertEqual(props['_ClipRect']['m_Type'],1)
        self.assertLess(props['_ClipRect']['m_DefValue[0]'],-100)
        self.assertGreater(props['_ClipRect']['m_DefValue[2]'],100)
        self.assertEqual(props['_TextureSampleAdd']['m_DefValue[3]'],0)
        self.assertEqual(len(source['m_ParsedForm']['m_PropInfo']['m_Props']),1)


if __name__=='__main__':unittest.main()
