"""Run in isolated Blender: a control/follower blend must remain one surface."""
import json,sys,tempfile
from pathlib import Path
from mathutils import Matrix,Vector
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'pmx2kk_export/engine'),str(ROOT/'tests')]
from core import map_bones
from source_shell import SourceShell,C,U
from test_deform_bones import rig

bones=rig();followers={};mapping,anchors,_=map_bones(bones,deform_sources=followers)
source={b['name']:b for b in bones}
runtime={}
for target,name in anchors.items():
    # A different neutral leg stance exercises both translation and rotation.
    p=U@Vector(source[name]['head']);p.x*=1.4
    runtime[target]=Matrix.Translation(p)
ends={f'cf_j_{a}_{s}':f'cf_j_{b}_{s}' for s in ('L','R') for a,b in [('thigh00','leg01'),('leg01','foot')]}
with tempfile.TemporaryDirectory(prefix='pmx2kk-deform-test-') as td:
    path=Path(td)/'rig.json';path.write_text(json.dumps(dict(bones=[dict(name=n,matrix=[x for row in m for x in row]) for n,m in runtime.items()])))
    profile=dict(target_rig_snapshot=str(path),bind_matrices={n:[x for row in m for x in row] for n,m in runtime.items()},uniform_source_scale=1.)
    fixed=SourceShell(profile,source,mapping,anchors,ends,{},followers)
    old=SourceShell(profile,source,mapping,anchors,ends,{})
    assert (old.desired(Vector((.1,.03,.49)),'skin-b-L')-old.desired(Vector((.1,.03,.49)),'ひざ.L')).length>.01
    for follower,driver in followers.items():
        target=mapping[follower]
        for p in (Vector((.12,.03,.5)),Vector((-.08,.02,.11))):
            desired=fixed.desired(p,driver)
            assert (fixed.desired(p,follower)-desired).length<1e-7
            for weight in (0.,.25,.5,.75,1.):
                blended=fixed.desired(p,follower)*weight+fixed.desired(p,driver)*(1-weight)
                assert (blended-desired).length<1e-7
                # Same output joint, same bind inverse and the same bent pose.
                point=fixed.bake(blended,{target:1.})
                bend=Matrix.Rotation(.9,4,'X')
                assert (bend@(U@point)-bend@(U@desired)).length<1e-6
print('DEFORM_SHELL_CONTINUITY_PASSED',len(followers))
