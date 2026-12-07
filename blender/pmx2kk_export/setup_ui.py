"""First-run setup UI; the current character scene is never changed."""
import os,subprocess
from pathlib import Path
import bpy
from bpy.props import StringProperty
from .common import ROOT,write_json,read_json,launch_owned_process,stop_process,release_process_job
from .setup.process_guard import SetupGate
from .setup.owned_player import recover_player
TASK=None
LAST={}
GATE=None


def environment_root():
    return Path(bpy.utils.user_resource('CONFIG',path='pmx2kk-environment',create=True))


def save_status(folder):
    LAST['workspace']=str(folder)
    write_json(environment_root()/'status.json',LAST)


def release_gate():
    global GATE
    if GATE:GATE.close();GATE=None


def cancel():
    global TASK,LAST
    try:
        if TASK:
            process,folder,log=TASK;stop_process(process);release_process_job(process);recover_player(folder);log.close();TASK=None
            LAST=dict(phase='cancelled',message='环境准备已取消，本次后台进程已退出，可重试')
            write_json(folder/'status.json',LAST)
            save_status(folder)
    finally:release_gate()

def poll():
    global TASK,LAST
    if TASK is None:return None
    process,folder,log=TASK
    try:
        if (folder/'status.json').is_file():LAST=read_json(folder/'status.json')
        if process.poll() is not None:
            try:
                if process.returncode==0 and LAST.get('phase')=='complete':
                    from . import preferences,CONFIG_KEYS
                    prefs=preferences(bpy.context)
                    if prefs is None:raise RuntimeError('插件未启用，环境已保存在 '+str(folder/'environment.json'))
                    for key in CONFIG_KEYS:setattr(prefs,key,LAST['config'][key])
                    bpy.ops.wm.save_userpref()
                elif LAST.get('phase')!='error':LAST=dict(phase='error',message='环境准备失败，请查看 '+str(folder/'setup.log'))
            finally:
                release_process_job(process);log.close();TASK=None;release_gate()
    except Exception as exc:LAST=dict(phase='error',message=str(exc))
    save_status(folder)
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:area.tag_redraw()
    return 1.0 if TASK else None

class KK_OT_setup(bpy.types.Operator):
    bl_idname='pmx2kk_scene.setup_environment';bl_label='环境配置 / 环境重配置'
    bl_description='选择 KK / KKS，强制校验并重新部署全部依赖；异常依赖下载最多重试 3 次，成功后切换到新环境'
    directory:StringProperty(subtype='DIR_PATH')
    filter_folder:bpy.props.BoolProperty(default=True,options={'HIDDEN'})
    @classmethod
    def poll(cls,context):
        from . import JOBS
        return TASK is None and not JOBS
    def invoke(self,context,event):
        from . import preferences
        prefs=preferences(context)
        if not self.directory and prefs and prefs.game:
            current=Path(prefs.game);manifest=current.parent/'installation.json'
            try:self.directory=read_json(manifest)['game'] if manifest.is_file() else str(current)
            except (OSError,ValueError,KeyError):self.directory=str(current)
        context.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
    def execute(self,context):
        global TASK,LAST,GATE
        log=None
        try:
            game=Path(self.directory).resolve()
            from .setup.game_profile import resolve_game
            game=resolve_game(game)
            GATE=SetupGate('Local\\PMX2KK.EnvironmentSetupUI')
            if not GATE.try_acquire():raise ValueError('另一个 Blender 正在配置 KK 环境，请等待或取消该任务后重试')
            from .setup.environment_store import select_workspace
            root=environment_root()
            folder=select_workspace(root,game,fresh=True)
            request=folder/'setup-request.json';write_json(request,dict(game=str(game),workspace=str(folder),download_cache=str(root/'downloads'),force_refresh=True))
            for name in ['status.json']:
                path=folder/name
                if path.exists():path.unlink()
            env=os.environ.copy()
            for key,part in [('BLENDER_USER_CONFIG','config'),('BLENDER_USER_SCRIPTS','scripts'),('BLENDER_USER_EXTENSIONS','extensions')]:
                path=folder/'worker-profile'/part;path.mkdir(parents=True,exist_ok=True);env[key]=str(path)
            log=(folder/'setup.log').open('w',encoding='utf8')
            process=launch_owned_process([bpy.app.binary_path,'--background','--factory-startup','--python-exit-code','1','--python',str(ROOT/'setup/worker.py'),'--',str(request)],stdout=log,stderr=subprocess.STDOUT,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
            TASK=(process,folder,log);LAST=dict(phase='starting',message='开始全量检查与环境重建；成功后替换配置，请保持 Blender 开启')
            save_status(folder)
            bpy.app.timers.register(poll,first_interval=1.0)
            return {'FINISHED'}
        except Exception as exc:
            if TASK:cancel()
            elif log:log.close()
            release_gate();self.report({'ERROR'},str(exc));return {'CANCELLED'}

class KK_OT_cancel_setup(bpy.types.Operator):
    bl_idname='pmx2kk_scene.cancel_setup';bl_label='取消环境准备'
    def execute(self,context):
        cancel()
        return {'FINISHED'}

class KK_OT_setup_folder(bpy.types.Operator):
    bl_idname='pmx2kk_scene.open_setup_folder';bl_label='打开环境 / 游戏依赖目录'
    runtime:bpy.props.BoolProperty(default=False)
    def execute(self,context):
        folder=Path(bpy.utils.user_resource('CONFIG',path='pmx2kk-environment'))
        if self.runtime:
            # Old status.json may still point at KK-Runtime, which has neither
            # the new dependencies nor the correct no-custom-DLL instructions.
            try:
                from .setup.dependencies import public_delivery
                from . import configuration
                from .setup.game_profile import detect
                kind=detect(configuration(context)['game'])['kind']
                folder=public_delivery(folder,kind=kind)
            except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        elif LAST.get('workspace'):folder=Path(LAST['workspace'])
        if not folder.is_dir():self.report({'ERROR'},'尚未生成该目录');return {'CANCELLED'}
        os.startfile(str(folder));return {'FINISHED'}

def draw(layout):
    global LAST
    if not LAST:
        saved=Path(bpy.utils.user_resource('CONFIG',path='pmx2kk-environment'))/'status.json'
        if saved.is_file():
            try:LAST=read_json(saved)
            except (OSError,ValueError):pass
    from . import preferences
    prefs=preferences(bpy.context)
    configured=bool(prefs and (prefs.game or prefs.fit_environment))
    layout.operator(KK_OT_setup.bl_idname,text='环境重配置' if configured else '环境配置',icon='TOOL_SETTINGS')
    if LAST:
        layout.label(text=LAST.get('message','')[:110])
        if LAST.get('runtime_folder'):
            layout.operator(KK_OT_setup_folder.bl_idname,text='打开 KK 公共依赖',icon='FILE_FOLDER').runtime=True
        if LAST.get('phase')=='error':layout.operator(KK_OT_setup_folder.bl_idname,text='打开环境日志',icon='FILE_FOLDER')
    if TASK:layout.operator(KK_OT_cancel_setup.bl_idname,icon='CANCEL')

CLASSES=(KK_OT_setup,KK_OT_cancel_setup,KK_OT_setup_folder)
