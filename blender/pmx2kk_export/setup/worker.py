"""First-run environment generation in the current Blender's background process."""
import hashlib,json,os,shutil,subprocess,sys,time,traceback,urllib.request,zipfile,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE))
from common import write_json,read_json,launch_owned_process,stop_process,release_process_job
from process_guard import SetupGate
from owned_player import record_player,recover_player,single_instance_error,event
from resource_store import sha,download,extract,obtain

def measure_player(shadow,workspace,measurements,executable,label,marker,child_env,status,timeout=1200,exit_timeout=15):
    """A completed marker is data readiness, never proof that Unity exited."""
    recover_player(workspace)
    marker_path=measurements/marker
    for path in [marker_path,measurements/'progress.txt',measurements/'error.txt']:
        if path.exists():path.unlink()
    status('measuring',label)
    startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
    unity_log=workspace/(Path(executable).stem+'-calibration.log')
    process=launch_owned_process([str(shadow/executable),'-screen-width','640','-screen-height','360','-screen-fullscreen','0','-logFile',str(unity_log)],cwd=shadow,env=child_env,startupinfo=startup)
    graceful=False
    try:
        record_player(workspace,process,shadow/executable)
        end=time.monotonic()+timeout
        while True:
            if single_instance_error(process.pid):raise RuntimeError('校准启动遇到 Player is already running；本次后台进程将自动回收，请稍后重试。日志：'+str(unity_log))
            if unity_log.is_file():
                with unity_log.open('rb') as incoming:
                    incoming.seek(max(0,unity_log.stat().st_size-65536))
                    tail=incoming.read().decode('utf8',errors='replace')
                if 'Invalid path in AssetBundleProvider:' in tail:
                    raise RuntimeError('游戏无法载入 StreamingAssets 启动资源；本次后台进程已停止。请检查所选安装的资源完整性。日志：'+str(unity_log))
            if (measurements/'error.txt').exists():raise RuntimeError((measurements/'error.txt').read_text(encoding='utf8'))
            if marker_path.exists():break
            if process.poll() is not None:raise RuntimeError(executable+' 校准进程提前退出（'+str(process.returncode)+'），请查看 '+str(unity_log)+' 和 calibration-game/BepInEx/LogOutput.log')
            if time.monotonic()>end:raise TimeoutError('校准超时，日志保留在 '+str(workspace))
            progress=measurements/'progress.txt'
            if progress.exists():status('measuring',label+'：'+progress.read_text(encoding='utf8'))
            time.sleep(1)
        status('closing','校准数据已写入，正在确认 '+executable+' 退出')
        try:process.wait(timeout=exit_timeout);graceful=True
        except subprocess.TimeoutExpired:event(workspace,'exit_timeout',pid=process.pid)
    finally:
        # Covers success, native popup, probe errors, timeout and Python errors.
        # Parent cancellation/crash is additionally covered by kill-on-close jobs.
        stop_process(process);release_process_job(process)
        event(workspace,'exit_confirmed',pid=process.pid,returncode=process.returncode,graceful=graceful)
        record=workspace/'owned-player.json'
        if record.exists() and read_json(record)['pid']==process.pid:record.unlink()


def run(request_path):
    request=read_json(request_path);workspace=Path(request['workspace']).resolve();workspace.mkdir(parents=True,exist_ok=True)
    game=Path(request['game']).resolve()
    def status(phase,message,**extra):write_json(workspace/'status.json',dict(phase=phase,message=message,**extra))
    def command(args,name,env=None,timeout=600):
        with (workspace/(name+'.log')).open('w',encoding='utf8') as log:
            subprocess.run([str(x) for x in args],stdout=log,stderr=subprocess.STDOUT,env=env,check=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW)
    def powershell(script,*args):command(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',script,*args],Path(script).stem)
    gate=None;short_root=None
    try:
        from game_profile import detect,required_files,resolve_game
        game=resolve_game(game)
        profile=detect(game)
        for relative in required_files(game):
            if not (game/relative).is_file():raise ValueError('KK / KKS 安装缺少 '+relative)
        gate=SetupGate()
        gate.acquire(lambda message:status('waiting',message))
        recover_player(workspace)
        status('dependencies','正在全量校验并重新部署当前版本依赖')
        force=bool(request.get('force_refresh',False))
        notify=lambda message:status('dependencies',message)
        checks=[]
        dep=workspace/'dependencies';dep.mkdir(exist_ok=True)
        rows=read_json(HERE/profile['lock'])
        sb3=workspace/'SB3Utility';sb3.mkdir(exist_ok=True)
        for row in rows:
            bundled=HERE/'packages'/row['name'];path=Path(request.get('download_cache',workspace/'downloads'))/row['name']
            path=obtain(row,bundled,path.parent,force=force,notify=notify)
            checks.append(dict(name=row['name'],path=str(path),sha256=sha(path)))
            if row['id']=='sb3':
                decoder_row=dict(name='7zr.exe',url='https://www.7-zip.org/a/7zr.exe',sha256='256feca8e274e5da655e2a284fabafd9f554365eb164862089dacd4e8276d282')
                decoder=obtain(decoder_row,HERE/'packages/7zr.exe',force=force,notify=notify)
                checks.append(dict(name='7zr.exe',path=str(decoder),sha256=sha(decoder)))
                command([decoder,'x',path,'-o'+str(sb3),'-y'],'extract-sb3')
                command([decoder,'l','-slt',path],'sb3-contents')
                from dependency_checks import verify_7z
                verify_7z(workspace/'sb3-contents.log',sb3)
            elif row['id']=='litjson':
                with zipfile.ZipFile(path) as z:
                    target=dep/'BepInEx/plugins/LitJSON.dll';target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read('lib/net20/LitJSON.dll'))
            else:extract(path,dep)
        from dependencies import python_dependencies,public_delivery,implant_template
        libraries=python_dependencies(workspace,force=force,notify=notify)
        implant=implant_template(force=force,notify=notify)
        checks.append(dict(name=implant.name,path=str(implant),sha256=sha(implant)))
        write_json(workspace/'dependency-checks.json',dict(schema=1,force_refresh=force,retries=3,archives=checks,python_libraries=str(libraries),python_files_verified=True,python_import_verified=True))
        status('preparing','依赖校验完成，正在创建新的隔离校准环境')
        powershell(HERE/'prepare_game.ps1','-Game',game,'-Workspace',workspace,'-Dependencies',dep)
        shadow=workspace/'calibration-game';measurements=workspace/'measurements';measurements.mkdir(exist_ok=True)
        # Unity 2019's Addressables can reduce a too-long StreamingAssets path
        # to a relative path. Launch via a short owned alias, keep the durable
        # calibration files in their installation-specific workspace.
        short_root=Path(tempfile.mkdtemp(prefix='pmx2kk-setup-'))
        alias=short_root/'game'
        powershell(HERE/'player_alias.ps1','-Game',shadow,'-Alias',alias)
        # Every run collects a new dataset. No successful marker survives a retry.
        for name in ['complete.txt','error.txt']:
            p=measurements/name
            if p.exists():p.unlink()
        child_env=dict(os.environ,PMX2KK_SETUP_OUTPUT=str(measurements))
        for executable,label,marker in [(profile['maker']+'.exe','生成原生基础卡','base-female.png'),('CharaStudio.exe','采集原生身体、头骨和嘴型','complete.txt')]:
            measure_player(alias,workspace,measurements,executable,label,marker,child_env,status)
        status('compiling','正在编译校准响应、生成本地材质模板和原生烘焙环境')
        powershell(HERE/'material_template.ps1','-Game',game,'-Sb3',sb3,'-Output',workspace/'material-template.unity3d')
        # Remove previous numerical caches before compiling newly measured samples.
        for relative in ['body-baseline/response.npz','body-baseline/response.json','body-response/trs-response.npz']:
            path=measurements/relative
            if path.exists():path.unlink()
        from finalize import finalize
        config=finalize(shadow,workspace,sb3)
        delivery=public_delivery(workspace,dep,profile['kind'])
        from dependency_checks import write_receipt
        write_receipt(workspace,config)
        # The diagnostic plugin stays only in the private shadow, never in delivery.
        status('complete','环境配置完成：全部依赖已校验并重新部署，游戏校准通过',config=config,runtime_folder=str(delivery))
    except Exception as exc:
        status('error',str(exc),traceback=traceback.format_exc());raise
    finally:
        if short_root:
            alias=short_root/'game'
            if alias.exists():os.rmdir(alias)
            short_root.rmdir()
        if gate:gate.close()

if __name__=='__main__':run(sys.argv[sys.argv.index('--')+1])
