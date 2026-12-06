import copy,json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from body_seam import build
from native_bake import mesh_payload as mp
from native_bake.seam import bake
from native_bake.head_quality import geometry

def surface():
    v=np.zeros(4,dtype=mp.VERTEX)
    v['v'][:,:3]=[[0,0,0],[1,0,0],[0,1,0],[1,1,0]]
    v['v'][:,3:6]=[0,0,1];v['v'][:,6:8]=[[0,0],[1,0],[0,1],[1,1]]
    v['weights'][:,0]=1
    return dict(vertices=v,triangles=[np.array([0,1,2,1,3,2],dtype=np.int32)],
                binds=np.eye(4)[None],shapes=[('mouth',100.,np.tile([0,.1,0],(4,1)))])

class SourceHeadPreservation(unittest.TestCase):
    def test_no_boundary_required_and_no_native_topology_cut(self):
        model=SimpleNamespace(base_vertices=np.zeros((4,3)),triangles=np.array([[0,1,2],[1,3,2]]),
                              names=['neck'],body_bones=[0],bind=np.eye(4)[None])
        # No source boundary is supplied. Closed/open/concave heads follow the
        # same non-stitching route rather than generating a new collar.
        result=build(model,{},None)
        self.assertEqual(result['kept_triangles'],model.triangles.ravel().tolist())
        self.assertEqual(result['added'],[]);self.assertEqual(result['changes'],[])
        self.assertEqual(result['triangles'],[]);self.assertTrue(result['connection_deferred'])

    def test_only_expression_basis_changes_and_body_remains_byte_identical(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);out=base/'assets';out.mkdir();face=surface()
            mp.write(out/'face.bin',face);(out/'body.bin').write_bytes(b'untouched body geometry/weights')
            matrix=np.tile([[1,0,0],[0,0,-1],[0,1,0]],(4,1,1));np.save(out/'face-linear.npy',matrix)
            items=[dict(kind='face',file=str(out/'face.bin')),dict(kind='body',file=str(out/'body.bin'))]
            report=bake(base,items,None,None,{},None,[]);result=mp.read(out/'face.bin')
            self.assertEqual(result['vertices'].tobytes(),face['vertices'].tobytes())
            self.assertTrue(np.array_equal(result['triangles'][0],face['triangles'][0]))
            self.assertTrue(np.allclose(result['shapes'][0][2],[[0,0,.1]]*4))
            self.assertEqual((out/'body.bin').read_bytes(),b'untouched body geometry/weights')
            self.assertEqual(report['face_added_vertices'],0)

    def test_old_bridge_cache_rejected_instead_of_leaking_into_head(self):
        with self.assertRaisesRegex(ValueError,'旧的颈部补面'):
            bake(Path('.'),[dict(kind='face',file='unused')],None,None,dict(triangles=[0,1,2]),None,[])

    def test_geometry_guard_rejects_extra_faces_and_uv_damage(self):
        original=surface();self.assertEqual(geometry(original,original)['added_vertices'],0)
        for kind in ('extra_vertex','extra_triangle','material_partition','uv'):
            actual=copy.deepcopy(original)
            if kind=='extra_vertex':actual['vertices']=np.r_[actual['vertices'],actual['vertices'][:1]]
            if kind=='extra_triangle':actual['triangles'][0]=np.r_[actual['triangles'][0],[0,2,3]]
            if kind=='material_partition':actual['triangles'].append(np.array([],dtype=np.int32))
            if kind=='uv':actual['vertices']['v'][0,6]=.4
            with self.subTest(kind=kind),self.assertRaises(ValueError):geometry(original,actual)

    def test_legacy_face_color_option_cannot_enable_gradient(self):
        from runtime_config import prepare
        with tempfile.TemporaryDirectory() as temp:
            job=Path(temp)
            data={'body-seam.json':dict(bindposes=[]),'auto-abmx.json':dict(target_rig_snapshot=str(job/'rig.json'),modifiers=[]),
                  'rig.json':dict(bones=[]),'source-physics.json':{},'source-head-color.json':[],
                  'recipe.json':dict(settings=dict(face_skin_match=True)),
                  'source-head-build.json':dict(parts=[dict(role='FACE')])}
            for name,value in data.items():(job/name).write_text(json.dumps(value),encoding='utf8')
            prepare(job);result=json.loads((job/'runtime036.json').read_text())
            self.assertTrue(result['preserveSourceHead']);self.assertFalse(result['skinColor']['enabled'])
            self.assertEqual(result['headSamples'],[])

if __name__=='__main__':unittest.main()
