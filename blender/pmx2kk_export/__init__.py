"""PMX2KK Scene Export: import, edit, export. No source PMX round trip."""
bl_info = {'name':'PMX2KK Scene Export','author':'PMX2KK contributors','version':(0,5,5,3),'blender':(4,5,0),
           'location':'File > Import / Export; 3D View > KK','description':'Export the edited character directly to a KK card and zipmod','category':'Import-Export'}

import importlib
import sys
import types
import json
import os
import subprocess
import time
import uuid
from pathlib import Path
# Blender reloads only the package entry point after replacing an installed ZIP.
# Cached children otherwise mix old common.py with new setup/export operators.
# Also handle retrying an enable after Blender removed a failed root import.
if 'unregister' in globals() and any(getattr(cls, 'is_registered', False) for cls in globals().get('CLASSES', ())):
    unregister()
_prefix = __name__ + '.'
for _name in list(sys.modules):
    if _name.startswith(_prefix):
        del sys.modules[_name]
for _name, _value in list(globals().items()):
    if isinstance(_value, types.ModuleType) and _value.__name__.startswith(_prefix):
        del globals()[_name]
importlib.invalidate_caches()
import bpy
from bpy.props import StringProperty, BoolProperty, FloatProperty, EnumProperty, PointerProperty, CollectionProperty, IntProperty
from bpy_extras.io_utils import ImportHelper, ExportHelper
from . import setup_ui, binding_ui
from .engine.bone_binding import BindingRequired
from .common import ROOT, ROLES, read_json, write_json, sha256, safe_name, dependency_errors, stop_process, launch_owned_process, release_process_job
from .scene_capture import find_armature, capture, members, semantic_metadata

PACKAGE=__package__
JOBS={}
LAST={}
CONFIG_KEYS=('game','sb3','shader_template','base_card','fit_environment')
_INTERFACE=read_json(ROOT/'engine/data/kk-source-head-interface.json')
_CHANNEL_LABELS={'eye_face.f00_def_cl':'闭眼','eye_face.f00_winkl_op':'左眼眨眼','eye_face.f00_winkr_op':'右眼眨眼',
                 'kuti_face.f00_def_op':'张嘴','kuti_face.f00_def_cl':'闭嘴','kuti_face.f00_pero_cl':'伸舌头'}
CHANNEL_ITEMS=[(name,_CHANNEL_LABELS.get(name,{'eye_face':'眼睛','kuti_face':'嘴部','mayuge':'眉毛'}.get(name.split('.')[0],'表情'))+' · '+name,name)
               for name in _INTERFACE['face_channels']+_INTERFACE['brow_channels']]


def preferences(context):
    entry=context.preferences.addons.get(PACKAGE)
    if entry:return entry.preferences
    return None


def configuration(context):
    prefs=preferences(context)
    config={key:bpy.path.abspath(getattr(prefs,key)) if prefs and getattr(prefs,key) else '' for key in CONFIG_KEYS}
    local=ROOT/'local-settings.json'
    if local.is_file():
        fallback=read_json(local)
        config={k:config[k] or fallback.get(k,'') for k in CONFIG_KEYS}
    return config


def enable_mmd(context):
    if hasattr(bpy.types.Object,'mmd_type') and hasattr(bpy.ops.mmd_tools,'import_model'):
        return
    import addon_utils
    modules=[m for m in addon_utils.modules() if m.__name__.endswith('mmd_tools')]
    if not modules:raise ValueError('导入 PMX 需要 MMD Tools：请先在 Blender 扩展中安装并启用 MMD Tools')
    module=modules[0]
    if not hasattr(bpy.types.Object,'mmd_type'):
        enabled=addon_utils.enable(module.__name__,default_set=False)
        if enabled is None:raise ValueError('MMD Tools 未能启用，请在偏好设置中检查该扩展')
    return module


class KKPreferences(bpy.types.AddonPreferences):
    bl_idname=PACKAGE
    game:StringProperty(name='KK / KKS 目录',subtype='DIR_PATH')
    sb3:StringProperty(name='SB3Utility 目录',subtype='DIR_PATH')
    shader_template:StringProperty(name='材质模板',subtype='FILE_PATH')
    base_card:StringProperty(name='基础女性卡',subtype='FILE_PATH')
    fit_environment:StringProperty(name='KK 环境校准',subtype='FILE_PATH')
    show_paths:BoolProperty(name='展开环境路径',default=False)
    def draw(self,context):
        l=self.layout
        l.label(text='Windows · Blender 4.5 LTS · KK / KKS')
        setup_ui.draw(l)
        l.operator('pmx2kk_scene.load_environment',text='高级：载入已有环境',icon='FILE_FOLDER')
        errors=dependency_errors(configuration(context))
        l.label(text='转换环境就绪' if not errors else '请点击环境配置，选择自己的 KK / KKS 目录',icon='CHECKMARK' if not errors else 'ERROR')
        l.prop(self,'show_paths')
        if self.show_paths:
            for key in CONFIG_KEYS:l.prop(self,key)
        l.label(text='环境重配置会全量检查并重新部署依赖。PMX 导入使用 MMD Tools。')


class KKExpression(bpy.types.PropertyGroup):
    target:EnumProperty(name='KK 表情',items=CHANNEL_ITEMS,default='kuti_face.f00_def_op')
    source:StringProperty(name='形态键 / 表情组')
    weight:FloatProperty(name='强度',default=1.,min=-2.,max=2.)


class KKCharacter(bpy.types.PropertyGroup):
    simplify_large_meshes:BoolProperty(name='允许简化超大网格',default=False,
        description='合并后的衣装或头发超过 60,000 顶点时，仅简化导出副本。导出后请检查细节和关节蒙皮')
    display_name:StringProperty(name='角色名称')
    face_skin_match:BoolProperty(name='面部肤色对齐身体',default=False)
    optional_body:BoolProperty(name='附带可选 KK 身体包',description='单独生成身体 zipmod 和示例卡；主卡仅显示原始 PMX 网格',default=True)
    height_mode:EnumProperty(name='身高',items=[('SOURCE','保留模型身高','按当前模型尺寸求解'),('NORMALIZED','统一 KK 基准','统一高度')],default='SOURCE')
    hair_physics:EnumProperty(name='配饰物理',items=[('AUTO','从当前物理骨链转换','衣装跟随 KK 身体，头发和配饰使用当前 MMD 物理链'),('STATIC','仅跟随身体','关闭独立头发和小配饰摆动')],default='AUTO')
    advanced:BoolProperty(name='高级设置',default=False)
    include_hidden:BoolProperty(name='包含隐藏网格',default=False,description='默认只导出当前视图可见的角色网格')
    expressions:CollectionProperty(type=KKExpression)
    expression_index:IntProperty(default=0)


class KK_OT_environment(bpy.types.Operator,ImportHelper):
    bl_idname='pmx2kk_scene.load_environment';bl_label='载入转换环境'
    filename_ext='.json';filter_glob:StringProperty(default='*.json',options={'HIDDEN'})
    def execute(self,context):
        try:
            data=read_json(self.filepath)
            if 'config' in data:data=data['config']
            errors=dependency_errors(data)
            if errors:raise ValueError('；'.join(errors))
            prefs=preferences(context)
            if not prefs:raise ValueError('请先在偏好设置中启用本插件')
            for key in CONFIG_KEYS:setattr(prefs,key,data[key])
            self.report({'INFO'},'转换环境已载入；保存 Blender 偏好设置即可保留')
            return {'FINISHED'}
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}


class KK_OT_import(bpy.types.Operator,ImportHelper):
    bl_idname='import_scene.pmx2kk_character';bl_label='PMX 角色（用于 KK）';bl_options={'UNDO'}
    filename_ext='.pmx';filter_glob:StringProperty(default='*.pmx',options={'HIDDEN'})
    scale:FloatProperty(name='导入比例',default=.08,min=.001,max=10.)
    def execute(self,context):
        before=set(bpy.data.objects)
        try:
            if context.mode!='OBJECT':raise ValueError('请先切换到物体模式再导入角色')
            enable_mmd(context)
            result=bpy.ops.mmd_tools.import_model(filepath=self.filepath,scale=self.scale)
            if 'FINISHED' not in result:raise ValueError('MMD Tools 导入未完成')
            created=set(bpy.data.objects)-before
            arms=[o for o in created if o.type=='ARMATURE']
            if len(arms)!=1:raise ValueError('导入结果需要恰好一套人物骨架')
            arm=arms[0];arm.pmx2kk_character.display_name=Path(self.filepath).stem
            for obj in context.selected_objects:obj.select_set(False)
            arm.hide_set(False);arm.select_set(True);context.view_layer.objects.active=arm
            for b in arm.data.bones:
                b['pmx2kk_original']=arm.pose.bones[b.name].mmd_bone.name_j or b.name
                b['pmx2kk_target']=''
            root,meshes,objects=members(context,arm)
            arm['pmx2kk_semantics']=json.dumps(semantic_metadata(arm,root,objects),ensure_ascii=False)
            self.report({'INFO'},'导入完成，可以编辑模型后直接导出 KK 人物')
            return {'FINISHED'}
        except Exception as exc:
            for obj in set(bpy.data.objects)-before:bpy.data.objects.remove(obj,do_unlink=True)
            self.report({'ERROR'},str(exc));return {'CANCELLED'}


def poll_jobs():
    for key,entry in list(JOBS.items()):
        task=entry['task'];state={}
        try:state=read_json(task/'task-status.json')
        except (OSError,ValueError):pass
        if state.get('job') and state.get('phase')=='converting':
            try:
                detail=read_json(Path(state['job'])/'status.json')
                state['message']=detail['message'];state['progress']=detail['progress']
            except (OSError,ValueError):pass
        state['elapsed']=int(time.monotonic()-entry['start']);state['task']=str(task)
        LAST.clear();LAST.update(state or dict(message='启动导出进程',task=str(task)))
        code=entry['process'].poll()
        if code is not None:
            release_process_job(entry['process'])
            entry['log'].close();del JOBS[key]
            if entry.get('cancelled'):LAST.update(phase='cancelled',message='已取消；源场景保持不变')
            elif LAST.get('phase')=='needs_binding':
                arm=entry.get('armature')
                try:
                    if arm and arm.name in bpy.data.objects:
                        binding_ui.receive(arm,LAST.get('binding_issues',[]),entry['target'])
                        binding_ui.queue_dialog(arm)
                    else:LAST.update(phase='error',message='待处理骨架已删除，请重新选择角色导出')
                except ReferenceError:LAST.update(phase='error',message='待处理骨架已删除，请重新选择角色导出')
            elif code!=0 and LAST.get('phase')!='error':LAST.update(phase='error',message='导出进程异常退出，请查看日志')
            elif code==0 and LAST.get('phase')!='complete':LAST.update(phase='error',message='导出进程未确认完整产物，请查看日志')
            if LAST.get('phase')=='needs_binding':continue
            for window in ([] if bpy.app.background else bpy.context.window_manager.windows):
                def draw(menu,ctx):menu.layout.label(text=LAST.get('message','导出结束')[:100])
                with bpy.context.temp_override(window=window):
                    bpy.context.window_manager.popup_menu(draw,title='PMX2KK',icon='ERROR' if LAST.get('phase')=='error' else 'INFO')
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:area.tag_redraw()
    return .5 if JOBS else None


def begin_export(context,target,arm=None):
    if JOBS:raise ValueError('已有导出任务正在运行')
    if setup_ui.TASK:raise ValueError('请等待环境准备完成后再导出')
    if bpy.app.version[:2]!=(4,5):raise ValueError('请使用 Blender 4.5 LTS')
    config=configuration(context);errors=dependency_errors(config)
    if errors:raise ValueError('；'.join(errors))
    target=Path(target).resolve().with_suffix('.zipmod')
    if not target.parent.is_dir():raise ValueError('请选择已存在的输出文件夹')
    if any(p.exists() for p in (target,target.with_suffix('.png'),target.with_name(target.stem+'-KKBody.zipmod'),target.with_name(target.stem+'-KKBody.png'))):raise ValueError('同名人物卡或 zipmod 已存在，请换一个导出名称')
    arm=arm or find_armature(context)
    binding_ui.require(arm)
    task=target.parent/'.pmx2kk-work'/('export-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8])
    task.mkdir(parents=True)
    try:metadata=capture(context,task/'input',arm=arm)
    except Exception as exc:
        import traceback
        write_json(task/'task-status.json',dict(phase='error',message=str(exc),traceback=traceback.format_exc()))
        LAST.clear();LAST.update(phase='error',message=str(exc),task=str(task))
        raise
    request=dict(schema=1,target=str(target),config=config,template_cache=str(target.parent/'.pmx2kk-cache'),
                 input_hashes={p.name:sha256(p) for p in (task/'input').iterdir() if p.is_file()})
    write_json(task/'request.json',request)
    env=os.environ.copy();env['PYTHONNOUSERSITE']='1';env['BLENDER_USER_CONFIG']=str(task/'profile/config');env['BLENDER_USER_EXTENSIONS']=str(task/'profile/extensions')
    log=open(task/'export.log','w',encoding='utf8')
    command=[bpy.app.binary_path,'--background','--factory-startup','--python-exit-code','1','--python',str(ROOT/'export_worker.py'),'--',str(task/'request.json')]
    try:
        process=launch_owned_process(command,stdout=log,stderr=subprocess.STDOUT,env=env,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    except Exception:log.close();raise
    JOBS[str(task)]=dict(task=task,process=process,log=log,start=time.monotonic(),armature=arm,target=str(target))
    LAST.clear();LAST.update(message='已创建当前场景快照，正在导出',task=str(task),phase='starting')
    if not bpy.app.timers.is_registered(poll_jobs):bpy.app.timers.register(poll_jobs,first_interval=.5)
    return task


class KK_OT_export(bpy.types.Operator,ExportHelper):
    bl_idname='export_scene.pmx2kk_character';bl_label='KK 人物（.zipmod + .png）'
    filename_ext='.zipmod';filter_glob:StringProperty(default='*.zipmod',options={'HIDDEN'})
    check_existing:BoolProperty(default=False,options={'HIDDEN'})
    def invoke(self,context,event):
        try:
            arm=find_armature(context)
            self.filepath=safe_name(arm.pmx2kk_character.display_name or arm.name)+'.zipmod'
            return super().invoke(context,event)
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
    def draw(self,context):
        self.layout.label(text='导出当前角色；源场景与原 PMX 保持不变。')
        try:settings=find_armature(context).pmx2kk_character
        except ValueError:return
        self.layout.prop(settings,'simplify_large_meshes')
        self.layout.label(text='衣装或头发合并后超过 60,000 顶点时启用')
        self.layout.label(text='仅简化导出副本，请复核细节和关节动作')
        self.layout.label(text='生成原始模型 .zipmod 与 .png；可附带独立 KKBody 包。')
    def execute(self,context):
        try:
            begin_export(context,self.filepath)
            self.report({'INFO'},'导出已启动，可在 KK 侧栏查看进度')
            return {'FINISHED'}
        except BindingRequired as exc:
            binding_ui.set_pending(exc.armature,Path(self.filepath).resolve())
            binding_ui.queue_dialog(exc.armature)
            self.report({'WARNING'},'请修正标红的骨骼绑定后点击继续')
            return {'FINISHED'}
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}


class KK_OT_cancel(bpy.types.Operator):
    bl_idname='pmx2kk_scene.cancel';bl_label='取消导出'
    def execute(self,context):
        if LAST.get('phase')=='publishing':self.report({'INFO'},'正在提交文件，请等待完成');return {'CANCELLED'}
        for entry in JOBS.values():
            entry['cancelled']=True;stop_process(entry['process'])
            write_json(entry['task']/'task-status.json',dict(phase='cancelled',message='已取消；源场景保持不变'))
        return {'FINISHED'}


class KK_OT_open(bpy.types.Operator):
    bl_idname='pmx2kk_scene.open_result';bl_label='打开输出文件夹'
    logs:BoolProperty(default=False)
    def execute(self,context):
        task=Path(LAST.get('task',''))
        if not task.is_dir():return {'CANCELLED'}
        bpy.ops.wm.path_open(filepath=str(task if self.logs else task.parent.parent))
        return {'FINISHED'}


class KK_OT_expression(bpy.types.Operator):
    bl_idname='pmx2kk_scene.expression';bl_label='表情绑定'
    remove:BoolProperty(default=False)
    def execute(self,context):
        try:
            settings=find_armature(context).pmx2kk_character
            if self.remove:
                if settings.expressions:settings.expressions.remove(min(settings.expression_index,len(settings.expressions)-1))
            else:settings.expressions.add();settings.expression_index=len(settings.expressions)-1
            return {'FINISHED'}
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}


class KK_PT_main(bpy.types.Panel):
    bl_label='PMX2KK';bl_idname='KK_PT_main';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='KK'
    def draw(self,context):
        l=self.layout
        row=l.row();row.enabled=not JOBS;row.operator('import_scene.pmx2kk_character',text='导入 PMX',icon='IMPORT')
        try:arm=find_armature(context)
        except ValueError:arm=None
        if arm:
            s=arm.pmx2kk_character;l.prop(s,'display_name')
            l.prop(s,'simplify_large_meshes')
            if s.simplify_large_meshes:l.label(text='仅简化超限副本，请复核细节和关节',icon='INFO')
            row=l.row();row.enabled=not JOBS;row.operator('pmx2kk_scene.bind_bones',text='检查骨骼绑定',icon='BONE_DATA').armature_name=arm.name
            row=l.row();row.enabled=not JOBS and setup_ui.TASK is None;row.operator('export_scene.pmx2kk_character',text='导出 KK 人物',icon='EXPORT')
        else:l.label(text='导入角色，或选中已有角色骨架')
        setup_ui.draw(l)
        if LAST:
            box=l.box();message=LAST.get('message','')
            for start in range(0,min(len(message),300),30):box.label(text=message[start:start+30])
            if JOBS:
                box.label(text=str(LAST.get('elapsed',0))+' 秒');box.operator('pmx2kk_scene.cancel',icon='CANCEL')
            else:
                box.operator('pmx2kk_scene.open_result',icon='FILE_FOLDER')
                box.operator('pmx2kk_scene.open_result',text='查看导出日志',icon='TEXT').logs=True
        if not arm:return
        l.prop(s,'advanced',icon='TRIA_DOWN' if s.advanced else 'TRIA_RIGHT')
        if not s.advanced:return
        l.prop(s,'height_mode');l.prop(s,'hair_physics');l.prop(s,'optional_body');l.prop(s,'include_hidden')
        l.label(text='头模保持独立；连接与配色只写入可选身体包')
        mat=context.object.active_material if context.object and context.object.type=='MESH' else None
        if mat:
            box=l.box();box.label(text='当前材质：'+mat.name);box.prop(mat,'pmx2kk_role')
        else:l.label(text='选中网格，可覆盖当前材质的角色分类')
        bone=context.active_bone
        if bone:
            if 'pmx2kk_target' in bone:l.prop(bone,'["pmx2kk_target"]',text='KK 骨骼覆盖')
            else:l.label(text='骨骼自定义属性 pmx2kk_target 可覆盖自动映射')
        box=l.box();box.label(text='表情默认自动匹配；仅填写需要覆盖的通道')
        for i,row in enumerate(s.expressions):
            sub=box.box();sub.prop(row,'target')
            mesh=context.object
            if mesh and mesh.type=='MESH' and mesh.data.shape_keys:sub.prop_search(row,'source',mesh.data.shape_keys,'key_blocks')
            else:sub.prop(row,'source')
            sub.prop(row,'weight')
        row=box.row();row.operator('pmx2kk_scene.expression',text='添加绑定',icon='ADD');row.operator('pmx2kk_scene.expression',text='移除末项',icon='REMOVE').remove=True


def menu_import(self,context):self.layout.operator(KK_OT_import.bl_idname,text='PMX 角色（用于 KK）')
def menu_export(self,context):self.layout.operator(KK_OT_export.bl_idname,text='KK 人物（.zipmod + .png）')
CLASSES=setup_ui.CLASSES+binding_ui.CLASSES+(KKPreferences,KKExpression,KKCharacter,KK_OT_environment,KK_OT_import,KK_OT_export,KK_OT_cancel,KK_OT_open,KK_OT_expression,KK_PT_main)


def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
    bpy.types.Object.pmx2kk_character=PointerProperty(type=KKCharacter)
    bpy.types.Object.pmx2kk_bindings=PointerProperty(type=binding_ui.KKBindings)
    binding_ui.reset_pending()
    bpy.app.handlers.load_post.append(binding_ui.reset_pending)
    bpy.types.Material.pmx2kk_role=EnumProperty(name='导出角色',items=ROLES,default='AUTO')
    bpy.types.TOPBAR_MT_file_import.append(menu_import);bpy.types.TOPBAR_MT_file_export.append(menu_export)


def unregister():
    binding_ui.cancel_timers()
    if binding_ui.reset_pending in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(binding_ui.reset_pending)
    setup_ui.cancel()
    if bpy.app.timers.is_registered(setup_ui.poll):bpy.app.timers.unregister(setup_ui.poll)
    for entry in JOBS.values():stop_process(entry['process']);release_process_job(entry['process']);entry['log'].close()
    JOBS.clear()
    if bpy.app.timers.is_registered(poll_jobs):bpy.app.timers.unregister(poll_jobs)
    bpy.types.TOPBAR_MT_file_import.remove(menu_import);bpy.types.TOPBAR_MT_file_export.remove(menu_export)
    del bpy.types.Material.pmx2kk_role;del bpy.types.Object.pmx2kk_character;del bpy.types.Object.pmx2kk_bindings
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)

