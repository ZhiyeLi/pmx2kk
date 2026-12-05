"""Incremental humanoid assignments. No geometry, pose or weights are edited."""
import json
import sys
import uuid
import bpy
from bpy.app.handlers import persistent
from bpy.props import StringProperty, BoolProperty, CollectionProperty, PointerProperty, EnumProperty
from .engine.bone_binding import SPECS, solve, BindingRequired

TIMERS=set()
SESSION=uuid.uuid4().hex

def changed(row,context):
    row.external_error=''
    # A changed ancestor may resolve a backend error on another slot. Local
    # structural errors are recomputed; backend issues will be checked again.
    if hasattr(row,'bone_name') and hasattr(row.id_data,'pmx2kk_bindings'):
        for entry in row.id_data.pmx2kk_bindings.entries:entry.external_error=''

class KKBindingRow(bpy.types.PropertyGroup):
    bone_name:StringProperty(name='源骨骼',update=changed)
    external_error:StringProperty(options={'HIDDEN'})

FOLLOW_ITEMS=[('NONE','请选择身体部位','')]+[(t,s['label'],t) for t,s in SPECS.items() if t.startswith('cf_j_')]
class KKFollowRow(bpy.types.PropertyGroup):
    target:EnumProperty(name='跟随身体部位',items=FOLLOW_ITEMS,default='NONE',update=changed)
    external_error:StringProperty(options={'HIDDEN'})

class KKBindings(bpy.types.PropertyGroup):
    entries:CollectionProperty(type=KKBindingRow)
    follows:CollectionProperty(type=KKFollowRow)
    show_all:BoolProperty(name='查看其余绑定',default=False)
    pending_target:StringProperty(options={'HIDDEN','SKIP_SAVE'})
    pending_session:StringProperty(options={'HIDDEN','SKIP_SAVE'})

def pending_target(arm):
    state=arm.pmx2kk_bindings
    return state.pending_target if state.pending_session==SESSION else ''

def set_pending(arm,target):
    state=arm.pmx2kk_bindings
    state.pending_target=str(target);state.pending_session=SESSION

def describe(arm):
    try:saved={b['name']:b for b in json.loads(arm.get('pmx2kk_semantics','{}')).get('bones',[])}
    except (ValueError,TypeError):saved={}
    bones=[];legacy={}
    for b in arm.data.bones:
        old=saved.get(b.name,{})
        mmd=getattr(arm.pose.bones.get(b.name),'mmd_bone',None)
        bones.append(dict(name=b.name,parent=b.parent.name if b.parent else None,
            original=getattr(mmd,'name_j','') or b.get('pmx2kk_original','') or old.get('original',''),
            english=getattr(mmd,'name_e','') or old.get('english','')))
        target=b.get('pmx2kk_target','')
        if target:legacy[b.name]=target
    return bones,legacy

def resolve(arm):
    state=arm.pmx2kk_bindings;bones,legacy=describe(arm)
    for target in SPECS:
        if target not in state.entries:state.entries.add().name=target
    assigned={row.name:row.bone_name for row in state.entries if row.bone_name}
    # Migrate unambiguous overrides once; never replace an existing choice.
    for target in SPECS:
        names=[n for n,t in legacy.items() if t==target]
        if target not in assigned and len(names)==1:assigned[target]=names[0]
    result=solve(bones,assigned,legacy)
    for target,name in result['bindings'].items():
        row=state.entries[target]
        if row.bone_name!=name:row.bone_name=name
    for row in state.entries:
        if row.external_error:result['errors'].setdefault(row.name,[]).append(row.external_error)
    auxiliary={}
    for row in state.follows:
        if row.name not in arm.data.bones:continue  # Deleted source no longer needs skin mapping.
        if row.target=='NONE':auxiliary[row.name]='请选择该骨骼跟随的身体部位'
        elif row.external_error:auxiliary[row.name]=row.external_error
    result['aux_errors']=auxiliary
    result['complete']=not result['errors'] and not auxiliary
    return result

def payload(arm):
    state=arm.pmx2kk_bindings
    anchors={r.name:r.bone_name for r in state.entries if r.bone_name and r.name in SPECS}
    overrides={r.name:r.target for r in state.follows if r.target!='NONE' and r.name in arm.data.bones}
    overrides.update({n:t for t,n in anchors.items() if t.startswith('cf_j_')})
    return anchors,overrides

def require(arm):
    result=resolve(arm)
    if not result['complete']:
        issues=[dict(target=t,message='；'.join(messages)) for t,messages in result['errors'].items()]
        issues += [dict(source=n,message=m) for n,m in result['aux_errors'].items()]
        exc=BindingRequired(issues);exc.armature=arm;raise exc
    return result

def receive(arm,issues,target=''):
    resolve(arm);state=arm.pmx2kk_bindings
    if target:set_pending(arm,target)
    for issue in issues:
        t=issue.get('target');n=issue.get('source')
        if t in SPECS:state.entries[t].external_error=issue['message']
        elif n and n in arm.data.bones:
            if n not in state.follows:state.follows.add().name=n
            state.follows[n].external_error=issue['message']

def queue_dialog(arm):
    # Defer only the dialog, never the export. Each retry requires Continue.
    if bpy.app.background:return
    def show():
        TIMERS.discard(show)
        try:
            if arm.name not in bpy.data.objects:return None
            window=next(iter(bpy.context.window_manager.windows),None)
            if window:
                with bpy.context.temp_override(window=window):
                    bpy.ops.pmx2kk_scene.bind_bones('INVOKE_DEFAULT',armature_name=arm.name)
        except (ReferenceError,RuntimeError):pass
        return None
    TIMERS.add(show);bpy.app.timers.register(show,first_interval=.1)

def cancel_timers():
    for callback in tuple(TIMERS):
        if bpy.app.timers.is_registered(callback):bpy.app.timers.unregister(callback)
    TIMERS.clear()

@persistent
def reset_pending(_=None):
    global SESSION
    cancel_timers()
    # SKIP_SAVE does not exclude custom PropertyGroup storage from .blend.
    # Explicitly forget continuation intent when loading/enabling the add-on.
    # A session token also works during register(), where Blender restricts
    # bpy.data access. Old stored targets cannot resume after enable/load.
    SESSION=uuid.uuid4().hex

def draw_row(layout,arm,row,messages):
    box=layout.column(align=True);box.alert=bool(messages)
    line=box.row(align=True)
    line.label(text=SPECS[row.name]['label'],icon='ERROR' if messages else 'CHECKMARK' if row.bone_name else 'BLANK1')
    line.prop_search(row,'bone_name',arm.data,'bones',text='')
    for message in messages:box.label(text=message)

class KK_OT_bind_bones(bpy.types.Operator):
    bl_idname='pmx2kk_scene.bind_bones';bl_label='检查人体骨骼绑定'
    armature_name:StringProperty(options={'HIDDEN'})
    def arm(self,context):
        if self.armature_name:
            arm=bpy.data.objects.get(self.armature_name)
            if not arm or arm.type!='ARMATURE':raise ValueError('待处理骨架已删除，请重新选择角色导出')
            return arm
        from .scene_capture import find_armature
        arm=find_armature(context);self.armature_name=arm.name;return arm
    def invoke(self,context,event):
        try:resolve(self.arm(context))
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        return context.window_manager.invoke_props_dialog(self,width=780,confirm_text='继续')
    def draw(self,context):
        arm=self.arm(context);state=arm.pmx2kk_bindings
        # Draw validates live edits without modifying RNA in Blender's draw context.
        from .engine.bone_binding import validate
        bones,_=describe(arm)
        errors=validate(bones,{r.name:r.bone_name for r in state.entries if r.bone_name})
        for row in state.entries:
            if row.external_error:errors.setdefault(row.name,[]).append(row.external_error)
        l=self.layout;l.label(text='角色：'+arm.name)
        l.label(text='只需修好红色项，再点击继续；其它空项会继续自动识别。')
        if pending_target(arm):l.label(text='绑定完成后将继续本次导出。',icon='EXPORT')
        if len(errors)>8:
            split=l.row();columns=[split.column(),split.column()]
            for i,(target,messages) in enumerate(errors.items()):draw_row(columns[i%2],arm,state.entries[target],messages)
        else:
            for target,messages in errors.items():draw_row(l,arm,state.entries[target],messages)
        for row in state.follows:
            if row.name not in arm.data.bones:continue
            box=l.column(align=True);box.alert=row.target=='NONE' or bool(row.external_error)
            box.label(text='网格影响骨：'+row.name);box.prop(row,'target')
            if row.external_error:box.label(text=row.external_error)
        if not errors and not any(r.target=='NONE' or r.external_error for r in state.follows if r.name in arm.data.bones):
            l.label(text='必需骨骼已就绪。点击继续可补全其余可识别项。',icon='CHECKMARK')
        l.prop(state,'show_all')
        if state.show_all:
            columns=l.row();left=columns.column();right=columns.column()
            for i,(target,info) in enumerate(SPECS.items()):
                if target not in errors:draw_row(left if i<len(SPECS)//2 else right,arm,state.entries[target],[])
    def execute(self,context):
        try:
            arm=self.arm(context);result=resolve(arm)
            if not result['complete']:
                self.report({'WARNING'},'仍有绑定需要修正，请处理红色项后继续')
                queue_dialog(arm);return {'FINISHED'}
            target=pending_target(arm)
            if target:
                addon=sys.modules[__package__]
                addon.begin_export(context,target,arm=arm)
                set_pending(arm,'')
                self.report({'INFO'},'骨骼绑定通过，已继续导出')
            else:self.report({'INFO'},'骨骼绑定已保存到当前角色')
            return {'FINISHED'}
        except BindingRequired as exc:
            queue_dialog(arm);return {'FINISHED'}
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
    def cancel(self,context):
        try:set_pending(self.arm(context),'')
        except ValueError:pass

CLASSES=(KKBindingRow,KKFollowRow,KKBindings,KK_OT_bind_bones)
