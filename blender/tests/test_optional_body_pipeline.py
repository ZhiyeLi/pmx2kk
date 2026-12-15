"""Exercise topology-changing stages together, with synthetic game resources."""
import copy,json,sys,tempfile,unittest,zipfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
try:
    from PIL import Image
    from native_bake import optional_body as ob,mesh_payload as mp
    from card import pack
except ImportError:
    ob=None


@unittest.skipIf(ob is None,'Optional resource dependencies unavailable')
class OptionalPipelineTests(unittest.TestCase):
    def test_native_matching_precedes_neck_extensions_and_keeps_both_surfaces(self):
        def cylinder(radius,low,high):
            angles=np.arange(8)*2*np.pi/8
            ring=np.c_[np.cos(angles),np.zeros(8),np.sin(angles)]
            v=np.zeros(16,dtype=mp.VERTEX)
            v['v'][:,:3]=np.r_[ring*radius+[0,low,0],ring*radius+[0,high,0]]
            v['v'][:,3:6]=np.tile(ring,(2,1));v['v'][:,6:8]=.5
            v['weights'][:,0]=1
            tri=np.array([[i,(i+1)%8,i+8] for i in range(8)]+[[(i+1)%8,(i+1)%8+8,i+8] for i in range(8)])
            return dict(vertices=v,triangles=[tri.ravel()],binds=np.tile(np.eye(4),(2,1,1)),shapes=[],aux={'colors':np.ones((16,4))})
        native=cylinder(1,0,1);face=cylinder(.6,.9,1.4)
        face['triangles'].insert(0,np.array([],int));face['shapes']=[('idle',100.,np.zeros((16,3)))]
        empty=dict(vertices=np.zeros(0,dtype=mp.VERTEX),triangles=[],binds=np.tile(np.eye(4),(2,1,1)),shapes=[])
        events=[];seen={}
        def native_resource(body,names,game):
            # The native resource contract uses exact vertex count AND order.
            np.testing.assert_array_equal(body['vertices'],native['vertices'])
            result=copy.deepcopy(body)
            extra=np.zeros(3,dtype=mp.VERTEX);extra['v'][:,:3]=[[0,-1,0],[.1,-1,0],[0,-1,.1]];extra['weights'][:,0]=1
            result['vertices']=np.r_[result['vertices'],extra]
            result['triangles'][0]=np.r_[result['triangles'][0],[16,17,18]]
            result['aux']['colors']=np.r_[result['aux']['colors'],np.ones((3,4))]
            events.append('native');seen['prepared']=copy.deepcopy(result)
            return result,dict(synthetic_resource=True)
        def package_resource(raw,path,token,body,bridge,*args):
            prepared=seen['prepared'];count=len(prepared['vertices'])
            np.testing.assert_array_equal(body['vertices'][:count],prepared['vertices'])
            self.assertTrue(any(set(row)=={16,17,18} for row in body['triangles'][0].reshape(-1,3)))
            self.assertGreater(len(body['vertices']),count+len(bridge['vertices']))
            self.assertEqual(len(body['aux']['colors']),len(body['vertices']))
            events.append('bundle');return b'body'
        with tempfile.TemporaryDirectory() as temp,ExitStack() as stack:
            root=Path(temp);work=root/'native-bake';assets=work/'assets';assets.mkdir(parents=True)
            (work/'standard/capture').mkdir(parents=True);(work/'output').mkdir()
            texture=assets/'skin.png';Image.new('RGBA',(8,8),'white').save(texture)
            items=[]
            for kind,data in [('face',face),('body',native),('outfit',empty),('hair',empty)]:
                filename=assets/(kind+'.bin');mp.write(filename,data)
                items.append(dict(kind=kind,file=str(filename),bones=['cf_J_N_FaceRoot'] if kind=='face' else ['cf_s_neck','cf_s_head'],textures=[str(texture)]*2))
            (assets/'assets.json').write_text(json.dumps(dict(key='test',items=items)))
            nodes=[]
            for name,y in [('cf_j_neck',1),('cf_j_head',1.5),('cf_s_neck',0),('cf_s_head',0),('cf_J_CheekLow_s_L',1.2),('cf_J_CheekLow_s_R',1.2)]:
                matrix=np.eye(4);matrix[1,3]=y;nodes.append(dict(name=name,world=matrix.flatten(order='F').tolist()))
            (work/'standard/capture/scene.json').write_text(json.dumps(dict(nodes=nodes)))
            (root/'recipe.json').write_text(json.dumps(dict(name='synthetic')))
            (root/'source-head-build.json').write_text(json.dumps(dict(parts=[dict(role='FACE')])))
            (root/'inspect.json').write_text(json.dumps(dict(materials=[])))
            (root/'auto-abmx.json').write_text(json.dumps(dict(neck_fit=dict(ring_vertices=list(range(8,16))))))
            prefix='abdata/chara/pmx2kk/testn51/'
            with zipfile.ZipFile(work/'output/Character.zipmod','w') as z:
                z.writestr('manifest.xml','<manifest><guid>test</guid><name>test</name><version>1</version><KK_UncensorSelector/></manifest>')
                for name in ('body','face','outfit'):z.writestr(prefix+name+'.unity3d',name.encode())
            colors=np.ones((16,4));tri=face['triangles'][1].reshape(-1,3)
            mocks=[(ob,'source_samples',lambda *a:(tri,colors,np.ones(3),[0],{})),
                   (ob,'brightest_skin',lambda *a:(np.ones(3),{})),
                   (ob,'boundary_trends',lambda *a:(np.zeros((len(a[-1]),3)),[])),
                   (ob,'normalized_body',lambda *a:(np.full((8,8,4),255,np.uint8),{})),
                   (ob,'empty_body',lambda raw,*a:raw),(ob,'fitted_body',package_resource),
                   (ob,'read_card',lambda *a:dict(blocks={'KKEx':pack({'com.deathweasel.bepinex.uncensorselector':[1,{}]})})),
                   (ob,'write_card',lambda card,path:Path(path).write_bytes(b'card'))]
            for module,name,value in mocks:stack.enter_context(patch.object(module,name,value))
            stack.enter_context(patch('native_bake.body_detail.transfer',native_resource))
            stack.enter_context(patch('native_bake.head_recovery.recover',lambda *a:(copy.deepcopy(empty),copy.deepcopy(face),tri,colors,dict(source_material_slots=[]))))
            stack.enter_context(patch('native_bake.head_recovery_bundle.move',lambda a,b,*rest:(a,b)))
            stack.enter_context(patch('native_bake.skin_materials.synchronize',lambda a,b,*rest:(a,b,{})))
            proof=ob.generate(work,root,root/'result',game=root)
            self.assertEqual(events,['native','bundle'])
            self.assertEqual(proof['head_added_faces'],0)
            self.assertTrue(proof['body_detail']['synthetic_resource'])
            with patch.object(ob,'brightest_skin',side_effect=AssertionError('body-only color lookup')):
                self.assertFalse(ob.generate(work,root,root/'source',with_body=False)['body_generated'])
            self.assertLess(proof['bottom_gap'],1e-6);self.assertLess(proof['top_gap'],1e-6)


if __name__=='__main__':unittest.main()
