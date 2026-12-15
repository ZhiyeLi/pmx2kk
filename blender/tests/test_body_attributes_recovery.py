import sys,tempfile,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from native_bake import mesh_payload as mp
from native_bake.body_attributes import read,write,FIELDS
from native_bake.body_color import brightest_skin,srgb
from native_bake.head_recovery import recover
try:
    from PIL import Image
except ImportError:Image=None
try:
    import UnityPy
except ImportError:UnityPy=None

class BodyAttributeTests(unittest.TestCase):
    @unittest.skipIf(UnityPy is None or Image is None,'Bundled UnityPy/Pillow dependencies not loaded')
    def test_serializers_keep_shader_channels_in_unity_canonical_order(self):
        from native_bake.body_bundle import geometry as legacy
        from native_bake.modern_mesh import geometry as modern
        n=3;vertices=np.zeros(n,dtype=mp.VERTEX);vertices['v'][:,:3]=[[0,0,0],[1,0,0],[0,1,0]];vertices['v'][:,3:6]=[0,0,1];vertices['v'][:,6:8]=[[.2,.3],[.4,.5],[.6,.7]];vertices['weights'][:,0]=1
        aux={key:np.arange(n*size,dtype=np.float32).reshape(n,size)/31 for key,size in FIELDS}
        for writer,uv_channel in ((legacy,3),(modern,4)):
            for has_colors in (False,True):
                attrs=dict(aux)
                if not has_colors:attrs['colors']=np.empty((0,4),np.float32)
                data=dict(vertices=vertices,binds=np.eye(4)[None],triangles=[np.array([0,1,2])],shapes=[],aux=attrs)
                mt={'m_Skin':[]} if writer is legacy else {'m_Shapes':{'channels':[]}}
                rt={'m_Materials':[{}]};writer(mt,rt,data,['bone'])
                vd=mt['m_VertexData'];channels=vd['m_Channels'];offset=0
                for c in channels:
                    if c['dimension']:
                        self.assertEqual(c['offset'],offset);offset+=c['dimension']*4
                self.assertEqual(len(vd['m_DataSize']),n*offset)
                uv=np.ndarray((n,2),dtype='<f4',buffer=vd['m_DataSize'],offset=channels[uv_channel]['offset'],strides=(offset,4))
                np.testing.assert_array_equal(uv,vertices['v'][:,6:8])

    def test_shader_attributes_survive_payload_rewrite(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'body.bin';n=7;vertices=np.zeros(n,dtype=mp.VERTEX)
            aux={key:np.arange(n*size,dtype=np.float32).reshape(n,size)/113 for key,size in FIELDS}
            data=dict(vertices=vertices,binds=np.eye(4)[None],triangles=[np.array([0,1,2])],shapes=[],aux=aux)
            mp.write(path,data);got=mp.read(path)
            for key in aux:np.testing.assert_array_equal(got['aux'][key],aux[key])
            got['triangles']=[np.array([0,2,3])];mp.write(path,got)
            for key in aux:np.testing.assert_array_equal(mp.read(path)['aux'][key],aux[key])
            with self.assertRaises(ValueError):read(str(path)+'.aux',n+1)

    @unittest.skipIf(Image is None,'Pillow dependency not loaded')
    def test_collapsed_uv_uses_opaque_cheeks_not_unrelated_atlas_pixels(self):
        from native_bake.body_color import source_samples
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'skin.png';pixels=np.full((32,32,4),255,np.uint8)
            pixels[16,16,:3]=[205,161,142];Image.fromarray(pixels).save(path)
            vertices=np.zeros(3,dtype=mp.VERTEX)
            vertices['v'][:,:3]=[[0,0,0],[1,0,0],[0,1,0]]
            vertices['v'][:,6:8]=[16.5/32,15.5/32]
            args=(dict(vertices=vertices,triangles=[np.array([],int),np.arange(3)]),[dict(role='FACE')],['',str(path)])
            cheeks=np.array([[.2,.3,0],[.4,.3,0]])
            _,_,color,seeds,_=source_samples(*args,cheeks)
            target,proof=brightest_skin(*args,seeds,color)
            self.assertEqual(proof['covered_opaque_pixels'],0)
            np.testing.assert_allclose(srgb(target),pixels[16,16,:3]/255)
            pixels[16,16,3]=0;Image.fromarray(pixels).save(path)
            with self.assertRaisesRegex(ValueError,'不透明'):source_samples(*args,cheeks)

    @unittest.skipIf(Image is None,'Pillow dependency not loaded')
    def test_highest_skin_luminance_excludes_separate_white_eye_island(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'skin.png';pixels=np.full((32,32,4),255,np.uint8);pixels[:,:16,:3]=[240,210,180];Image.fromarray(pixels).save(path)
            vertices=np.zeros(6,dtype=mp.VERTEX);vertices['v'][:,:3]=[[0,0,0],[1,0,0],[0,1,0],[3,0,0],[4,0,0],[3,1,0]]
            vertices['v'][:,6:8]=[[.05,.1],[.4,.1],[.05,.9],[.6,.1],[.95,.1],[.6,.9]]
            face=dict(vertices=vertices,triangles=[np.array([],int),np.arange(6)])
            target,proof=brightest_skin(face,[dict(role='FACE')],['',str(path)],[0])
            np.testing.assert_allclose(srgb(target),np.array([240,210,180])/255)
            self.assertGreater(proof['covered_opaque_pixels'],0)

    @unittest.skipIf(Image is None,'Pillow dependency not loaded')
    def test_recovery_copies_connected_skin_and_excludes_outside_hair(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'skin.png';Image.fromarray(np.tile(np.array([240,210,180,255],np.uint8),(8,8,1))).save(path)
            v=np.zeros(6,dtype=mp.VERTEX);v['v'][:,:3]=[[-1,1,.1],[-.5,0,.1],[.5,0,.1],[1,1,.1],[.5,2,.1],[-.5,2,.1]]
            tri=np.array([[0,1,2],[0,2,3],[0,3,4],[0,4,5]]);face=dict(vertices=v,triangles=[tri.ravel()],shapes=[])
            ov=np.zeros(8,dtype=mp.VERTEX);ov[:6]=v;ov['v'][6,:3]=[0,1.5,-.4];ov['v'][7,:3]=[3,1.5,0];ov['v'][:,6:8]=.3
            outfit=dict(vertices=ov,triangles=[np.array([4,5,6,4,5,7])],shapes=[])
            hair=np.array([[x,y,z] for x in (-1.2,1.2) for y in (1.5,2) for z in (-.6,.5)])
            result,combined,ct,colors,proof=recover(face,tri,outfit,hair,[str(path)],np.tile([240/255,210/255,180/255,1],(6,1)))
            self.assertEqual(proof['source_skin_triangles'],1);self.assertEqual(proof['outfit_removed_triangles'],[[0]])
            self.assertEqual(proof['invented_head_triangles'],0)
            np.testing.assert_array_equal(result['vertices'],ov[[4,5,6]])

if __name__=='__main__':unittest.main()
