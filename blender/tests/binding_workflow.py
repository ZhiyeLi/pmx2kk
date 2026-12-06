"""Run in an isolated Blender 4.5 process; exercises the real registered RNA."""
import sys,json,tempfile
import io,time
from types import SimpleNamespace
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import pmx2kk_export as addon
from pmx2kk_export import binding_ui as ui
from pmx2kk_export.engine.bone_binding import SPECS,BindingRequired
from pmx2kk_export.scene_capture import capture
addon.register()

# Build a humanoid fixture, including optional spine/shoulder subdivisions.
bpy.ops.object.armature_add();arm=bpy.context.object;arm.name='Binding fixture'
bpy.ops.object.mode_set(mode='EDIT');arm.data.edit_bones.remove(arm.data.edit_bones[0])
for i,(target,info) in enumerate(SPECS.items()):
    b=arm.data.edit_bones.new(target);b.head=(i*.02,0,1);b.tail=(i*.02,0,1.1)
for target,info in SPECS.items():
    parent=info['parent']
    if target=='cf_j_spine03':parent='cf_j_spine02'
    if target.startswith('cf_j_arm00_'):parent='cf_j_shoulder_'+target[-1]
    if parent:arm.data.edit_bones[target].parent=arm.data.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
assert ui.resolve(arm)['complete']
state=arm.pmx2kk_bindings;original=ui.payload(arm)[0].copy()

# Dialog failures must wait for a click. Fake only scheduling and the final
# expensive converter; all validation/assignments/operator RNA stay real.
scheduled=[];calls=[]
ui.queue_dialog=lambda a:scheduled.append(a.name)
original_begin=addon.begin_export
addon.begin_export=lambda context,target,arm=None:calls.append((target,arm.name))
ui.set_pending(arm,str(ROOT/'work/binding-tests/result.zipmod'))
state.entries['eye_L'].bone_name='eye_R'
result=ui.resolve(arm)
assert set(result['errors'])=={'eye_L','eye_R'},result['errors']
bpy.ops.pmx2kk_scene.bind_bones('EXEC_DEFAULT',armature_name=arm.name)
assert len(scheduled)==1 and not calls and ui.pending_target(arm)

# Fix only the wrong red choice. Its previously duplicated partner must not
# carry a stale red error. Unassigned known slots should refill automatically.
state.entries['eye_L'].bone_name='eye_L';state.entries['cf_j_hand_L'].bone_name=''
bpy.ops.object.armature_add();other=bpy.context.object;other.name='Do not export this'
bpy.ops.pmx2kk_scene.bind_bones('EXEC_DEFAULT',armature_name=arm.name)
assert calls==[(str(ROOT/'work/binding-tests/result.zipmod'),arm.name)]
assert not ui.pending_target(arm) and ui.payload(arm)[0]==original
addon.begin_export=original_begin
print('PASS repeated Continue, auto-fill, selected-character isolation',flush=True)

# Source shoulder and arm branches need not share KK/VRM's strict hierarchy.
# Real RNA selection + Continue must accept the parallel branch, including a
# retry that only fixes one red upper-arm slot.
bpy.context.view_layer.objects.active=arm
bpy.ops.object.mode_set(mode='EDIT')
for side in ('L','R'):arm.data.edit_bones['cf_j_arm00_'+side].parent=arm.data.edit_bones['cf_j_spine01']
bpy.ops.object.mode_set(mode='OBJECT')
assert ui.require(arm)['complete']
state.entries['cf_j_arm00_L'].bone_name='cf_j_thigh00_L'
assert 'cf_j_arm00_L' in ui.resolve(arm)['errors']
state.entries['cf_j_arm00_L'].bone_name='cf_j_arm00_L'
state.entries['cf_j_hand_L'].bone_name=''
bpy.ops.pmx2kk_scene.bind_bones('EXEC_DEFAULT',armature_name=arm.name)
assert ui.require(arm)['complete'] and ui.payload(arm)[0]==original
print('PASS source parallel arm branches and manual retry',flush=True)

# Structured asynchronous errors surface only the unresolved source bones.
ui.receive(arm,[dict(source='cf_j_head',message='backend skin test')],'/tmp/test.zipmod')
assert ui.resolve(arm)['aux_errors']=={'cf_j_head':'请选择该骨骼跟随的身体部位'}
state.follows['cf_j_head'].target='cf_j_head'
assert ui.resolve(arm)['complete']
ui.receive(arm,[dict(target='eye_L',message='backend eye test')])
assert 'eye_L' in ui.resolve(arm)['errors']
state.entries['eye_L'].bone_name='eye_L'
assert ui.resolve(arm)['complete']
print('PASS backend issues and stale-error recovery',flush=True)

# A lightweight layout records alert inheritance; this checks the real draw
# code without pretending that a background Blender has displayed a popup.
class Layout:
    def __init__(self,alerts,parent=None):self.alerts=alerts;self.parent=parent;self.alert=False
    def row(self,**kw):return Layout(self.alerts,self)
    column=row
    def label(self,**kw):pass
    def prop(self,*a,**kw):pass
    def prop_search(self,row,*a,**kw):
        n=self;red=False
        while n: red=red or n.alert;n=n.parent
        self.alerts[row.name]=red
alerts={}
ui.draw_row(Layout(alerts),arm,state.entries['eye_L'],['Invalid'])
ui.draw_row(Layout(alerts),arm,state.entries['eye_R'],[])
assert alerts=={'eye_L':True,'eye_R':False}
print('PASS red highlight limited to failed rows',flush=True)

# A completed background preflight job must route back to this same armature
# instead of becoming an unstructured process-exit error.
task=Path(tempfile.mkdtemp(prefix='pmx2kk-binding-job-'))
(task/'task-status.json').write_text(json.dumps(dict(phase='needs_binding',message='repair',
    binding_issues=[dict(target='eye_R',message='worker eye test')])),encoding='utf8')
joblog=io.StringIO();before_calls=len(calls);before_scheduled=len(scheduled)
addon.JOBS[str(task)]=dict(task=task,process=SimpleNamespace(poll=lambda:1),log=joblog,
    start=time.monotonic(),armature=arm,target=str(task/'result.zipmod'))
assert addon.poll_jobs() is None
assert addon.LAST['phase']=='needs_binding' and not addon.JOBS and joblog.closed
assert len(scheduled)==before_scheduled+1 and len(calls)==before_calls
assert arm.pmx2kk_bindings.entries['eye_R'].external_error=='worker eye test'
arm.pmx2kk_bindings.entries['eye_R'].bone_name='eye_R'
print('PASS asynchronous worker failure returns to binding',flush=True)

# The export button intercepts binding failures before creating a snapshot or
# launching a worker, even when a conversion environment is already ready.
old_config=addon.configuration;old_errors=addon.dependency_errors
addon.configuration=lambda context:{};addon.dependency_errors=lambda cfg:[]
state.entries['cf_j_head'].bone_name='missing bone'
bpy.context.view_layer.objects.active=arm
result=bpy.ops.export_scene.pmx2kk_character('EXEC_DEFAULT',filepath=str(task/'blocked.zipmod'))
assert result=={'FINISHED'} and not (task/'.pmx2kk-work').exists()
assert ui.pending_target(arm)==str(task/'blocked.zipmod')
state.entries['cf_j_head'].bone_name='cf_j_head'
addon.configuration=old_config;addon.dependency_errors=old_errors
print('PASS export interception occurs before work creation',flush=True)

# Scene capture includes manual anchors and overrides without mutating pose.
bpy.ops.mesh.primitive_plane_add();mesh=bpy.context.object;mesh.parent=arm
mod=mesh.modifiers.new('Skin','ARMATURE');mod.object=arm
group=mesh.vertex_groups.new(name='cf_j_head');group.add([0,1,2,3],1,'REPLACE')
mat=bpy.data.materials.new('face');mat.use_nodes=True;mesh.data.materials.append(mat)
mesh.shape_key_add(name='Basis');key=mesh.shape_key_add(name='Smile');key.data[0].co.z=.05;key.value=.3
before=(key.value,mesh.matrix_world.copy(),bpy.context.object.name)
out=Path(tempfile.mkdtemp(prefix='pmx2kk-binding-test-'))
metadata=capture(bpy.context,out/'input',arm=arm)
assert metadata['bone_bindings']==original and metadata['bone_overrides']['cf_j_head']=='cf_j_head'
assert before==(key.value,mesh.matrix_world,bpy.context.object.name)
print('PASS captured assignments without scene mutations',flush=True)

# Save/reopen preserves bindings, but never persists pending export intent.
ui.set_pending(arm,'/tmp/must-not-resume.zipmod')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'bindings.blend'))
name=arm.name;bpy.ops.wm.open_mainfile(filepath=str(out/'bindings.blend'))
arm=bpy.data.objects[name]
assert ui.payload(arm)[0]==original
assert not ui.pending_target(arm)
addon.unregister();addon.register();addon.unregister()
print('PASS persistence, pending cancellation on reload and clean re-registration',flush=True)
print('ALL BINDING WORKFLOW CHECKS PASSED',flush=True)
