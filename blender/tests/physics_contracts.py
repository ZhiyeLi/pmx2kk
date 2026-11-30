"""Regression inputs for secondary weights and scene joint semantics."""
import sys,json,math
from pathlib import Path
from types import SimpleNamespace as NS
import bpy
import numpy as np
from mathutils import Matrix
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'pmx2kk_export/engine')]
from body_follow import BodyFollow
from pmx2kk_export.scene_capture import semantic_metadata
results=[]

def surface(scale):
    follow=BodyFollow.__new__(BodyFollow);follow.reach=.1*scale;follow.stats={}
    points=np.array([[i*.001*scale,0,0] for i in range(12)])
    obj=NS(data=NS(edges=[NS(vertices=(i,i+1)) for i in range(11)]))
    primary=[{'cf_j_spine02':1.} for _ in points]
    primary[9]={'cf_j_arm00_L':1.};primary[10]={'cf_j_leg01_L':1.};primary[11]={'cf_j_neck':1.}
    rows=[{'cf_j_spine02':.2,'cf_j_bust02_L':.8} if i%2 else {'cf_j_spine02':1.} for i in range(9)]+primary[9:]
    out=follow.smooth(obj,points,primary,rows)
    assert out[9:]==primary[9:],'smoothing altered limb/neck weights'
    assert all(len(r)<=4 and abs(sum(r.values())-1)<1e-7 and min(r.values())>=0 for r in out)
    initial=np.array([r.get('cf_j_bust02_L',0) for r in rows[:9]])
    final=np.array([r.get('cf_j_bust02_L',0) for r in out[:9]])
    assert np.abs(np.diff(final)).max()<np.abs(np.diff(initial)).max()*.5
    assert final.max()>.1,'secondary motion erased'
    return out
a=surface(1);b=surface(3.2)
assert all(np.allclose(list(x.values()),list(y.values())) for x,y in zip(a,b))
results.append('Secondary weights smooth discontinuities, retain limbs, normalize and scale consistently')

bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.object.armature_add();arm=bpy.context.object
rigids=[NS(name=n,mmd_type='RIGID_BODY',mmd_rigid=NS(bone='Bone',size=(.1,.1,.1),type='1'),matrix_world=Matrix.Identity(4)) for n in ['A','B']]
constraint=NS(object1=rigids[0],object2=rigids[1],**{key:value for axis in 'xyz' for key,value in [('use_limit_ang_'+axis,axis=='x'),('limit_ang_'+axis+'_lower',-.2),('limit_ang_'+axis+'_upper',.3)]})
joint=NS(mmd_type='JOINT',rigid_body_constraint=constraint)
out=semantic_metadata(arm,None,rigids+[joint])['physics']['joints'][0]
assert (out['src_rigid'],out['dest_rigid'])==(0,1)
assert out['minimum_rotation']==[-.2,-math.pi,-math.pi]
assert out['maximum_rotation']==[.3,math.pi,math.pi]
results.append('Both joint endpoints survive capture; disabled angular limits remain free')
folder=ROOT/'work/physics041';folder.mkdir(exist_ok=True)
(folder/'contracts.json').write_text(json.dumps(results,indent=2),encoding='utf8')
print('PHYSICS_CONTRACTS_PASSED',*results,sep='\n')
