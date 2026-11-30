"""First-run environment generation in the current Blender's background process."""
import hashlib,json,os,shutil,subprocess,sys,time,traceback,urllib.request,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE))
from common import write_json,read_json

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def download(row,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file() and sha(path)==row['sha256']:return path
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(row['url'],headers={'User-Agent':'PMX2KK-Setup/0.4.6'}),timeout=30) as response:data=response.read()
            if hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Download checksum mismatch: '+row['name'])
            temporary=path.with_suffix(path.suffix+'.partial');temporary.write_bytes(data);temporary.replace(path);return path
        except Exception:
            if attempt==3:raise
            time.sleep(1)

def extract(path,destination):
    destination=Path(destination).resolve()
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            target=(destination/entry.filename).resolve()
            if not target.is_relative_to(destination):raise ValueError('Archive path escapes destination')
            if (entry.external_attr>>16)&0o170000==0o120000:raise ValueError('Archive symlink refused')
        archive.extractall(destination)

def run(request_path):
    request=read_json(request_path);workspace=Path(request['workspace']).resolve();workspace.mkdir(parents=True,exist_ok=True)
    game=Path(request['game']).resolve()
    def status(phase,message,**extra):write_json(workspace/'status.json',dict(phase=phase,message=message,**extra))
    def command(args,name,env=None,timeout=600):
        with (workspace/(name+'.log')).open('w',encoding='utf8') as log:
            subprocess.run([str(x) for x in args],stdout=log,stderr=subprocess.STDOUT,env=env,check=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW)
    def powershell(script,*args):command(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',script,*args],Path(script).stem)
    try:
        for relative in ['Koikatu.exe','CharaStudio.exe','abdata/chara/oo_base.unity3d','abdata/studio/mat/00.unity3d']:
            if not (game/relative).is_file():raise ValueError('请选择原版 KK 完整安装目录：缺少 '+relative)
        status('dependencies','正在准备固定版本依赖（首次需要联网）')
        dep=workspace/'dependencies';dep.mkdir(exist_ok=True)
        rows=read_json(HERE/'dependencies.lock.json')
        sb3=workspace/'SB3Utility';sb3.mkdir(exist_ok=True)
        for row in rows:
            bundled=HERE/'packages'/row['name'];path=workspace/'downloads'/row['name']
            if bundled.is_file():
                if sha(bundled)!=row['sha256']:raise ValueError('Bundled dependency checksum mismatch')
                path=bundled
            else:download(row,path)
            if row['id']=='sb3':
                decoder=HERE/'packages/7zr.exe'
                if sha(decoder)!='256feca8e274e5da655e2a284fabafd9f554365eb164862089dacd4e8276d282':raise ValueError('Archive decoder checksum mismatch')
                command([decoder,'x',path,'-o'+str(sb3),'-y'],'extract-sb3')
            elif row['id']=='litjson':
                with zipfile.ZipFile(path) as z:
                    target=dep/'BepInEx/plugins/LitJSON.dll';target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read('lib/net20/LitJSON.dll'))
            else:extract(path,dep)
        status('preparing','正在创建隔离校准环境；不载入已有卡或 mod')
        powershell(HERE/'prepare_game.ps1','-Game',game,'-Workspace',workspace,'-Dependencies',dep)
        shadow=workspace/'calibration-game';measurements=workspace/'measurements';measurements.mkdir(exist_ok=True)
        # Every run collects a new dataset. No successful marker survives a retry.
        for name in ['complete.txt','error.txt']:
            p=measurements/name
            if p.exists():p.unlink()
        child_env=dict(os.environ,PMX2KK_SETUP_OUTPUT=str(measurements))
        for executable,label,marker in [('Koikatu.exe','生成原生基础卡','base-female.png'),('CharaStudio.exe','采集原生身体、头骨和嘴型','complete.txt')]:
            status('measuring',label)
            marker_path=measurements/marker
            if marker_path.exists():marker_path.unlink()
            startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
            process=subprocess.Popen([str(shadow/executable),'-screen-width','640','-screen-height','360','-screen-fullscreen','0'],cwd=shadow,env=child_env,startupinfo=startup)
            try:
                end=time.monotonic()+1200
                while not marker_path.exists():
                    if (measurements/'error.txt').exists():raise RuntimeError((measurements/'error.txt').read_text(encoding='utf8'))
                    if process.poll() is not None:raise RuntimeError('校准游戏提前退出，请查看 calibration-game/BepInEx/LogOutput.log')
                    if time.monotonic()>end:raise TimeoutError('校准超时，日志保留在 '+str(workspace))
                    progress=measurements/'progress.txt'
                    if progress.exists():status('measuring',label+'：'+progress.read_text(encoding='utf8'))
                    time.sleep(1)
                try:process.wait(timeout=15)
                except subprocess.TimeoutExpired:process.terminate();process.wait(timeout=10)
            finally:
                if process.poll() is None:process.terminate();process.wait(timeout=10)
        status('compiling','正在编译校准响应、生成本地材质模板和游戏运行库')
        powershell(HERE/'material_template.ps1','-Game',game,'-Sb3',sb3,'-Output',workspace/'material-template.unity3d')
        # Remove previous numerical caches before compiling newly measured samples.
        for relative in ['body-baseline/response.npz','body-baseline/response.json','body-response/trs-response.npz']:
            path=measurements/relative
            if path.exists():path.unlink()
        from finalize import finalize
        config=finalize(shadow,workspace,sb3)
        runtime=workspace/'PMX2KK.SourceHeadBridge.dll'
        powershell(HERE.parent/'engine/runtime/build.ps1','-Game',shadow,'-Output',runtime)
        delivery=workspace/'KK-Runtime';shutil.copytree(dep,delivery,dirs_exist_ok=True)
        shutil.copy2(runtime,delivery/'BepInEx/plugins/PMX2KK.SourceHeadBridge.dll')
        # The diagnostic plugin stays only in the private shadow, never in delivery.
        status('complete','转换环境已生成；游戏运行依赖已放入 KK-Runtime',config=config,runtime_folder=str(delivery))
    except Exception as exc:
        status('error',str(exc),traceback=traceback.format_exc());raise

if __name__=='__main__':run(sys.argv[sys.argv.index('--')+1])
