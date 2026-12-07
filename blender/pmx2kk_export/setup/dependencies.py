"""Pinned public dependencies, installed only into an owned workspace."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _helpers():
    # The acquisition layer is independent of the Blender/game setup worker.
    sys.path.insert(0, str(HERE))
    from resource_store import download,extract,sha
    return download,extract,sha


def game_dependencies(workspace, kind='KK', force=False, notify=lambda message:None):
    _helpers()
    from resource_store import obtain,extract
    workspace = Path(workspace)
    destination = workspace / 'dependencies'
    destination.mkdir(parents=True, exist_ok=True)
    for row in json.loads((HERE / ('dependencies-kks.lock.json' if kind=='KKS' else 'dependencies.lock.json')).read_text()):
        if row['id'] == 'sb3':
            continue
        path=obtain(row,HERE/'packages'/row['name'],force=force,notify=notify)
        if row['id'] == 'litjson':
            import zipfile
            with zipfile.ZipFile(path) as z:
                output = destination / 'BepInEx/plugins/LitJSON.dll'
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(z.read('lib/net20/LitJSON.dll'))
        else:
            extract(path, destination)
    return destination


def python_dependencies(workspace,force=False,notify=lambda message:None):
    """Use shipped wheels without pip, admin rights or an external Python."""
    if sys.version_info[:2] != (3, 11) or sys.platform != 'win32':
        raise ValueError('0.5.5 的资源烘焙支持 Windows x64 / Blender 4.5 的 Python 3.11')
    _helpers()
    from resource_store import obtain
    lock = HERE / 'python-wheels.lock.json'
    # Blender's Windows manifest does not enable long paths for every native
    # extension. This is a pinned library cache only, never game calibration.
    # Keep it outside per-export cleanup: loaded .pyd files are locked on Windows.
    rows = json.loads(lock.read_text())
    archives=[]
    for row in rows:
        wheel = HERE / 'wheels' / row['file']
        archives.append(obtain(row,wheel,force=force,notify=notify))
    from python_cache import ensure
    destination=ensure(archives,lock.read_bytes(),force=force,notify=notify)
    sys.path.insert(0, str(destination))
    import UnityPy
    return destination


def implant_template(force=False,notify=lambda message:None):
    _helpers()
    from resource_store import obtain
    row = json.loads((HERE / 'native-assets.lock.json').read_text())[0]
    path = HERE / 'packages' / row['name']
    return obtain(row,path,force=force,notify=notify)


def public_delivery(workspace, prepared=None, kind='KK'):
    """Build the current public-only handoff even when upgrading an old setup."""
    import shutil
    workspace = Path(workspace)
    source = Path(prepared) if prepared else game_dependencies(workspace / ('public-dependency-cache051-'+kind),kind)
    destination = workspace / (kind+'-Dependencies-0.5.5')
    shutil.copytree(source, destination, dirs_exist_ok=True)
    shutil.copytree(HERE / 'licenses', destination / 'licenses', dirs_exist_ok=True)
    shutil.copy2(HERE / ('dependencies-kks.lock.json' if kind=='KKS' else 'dependencies.lock.json'), destination / 'dependencies.lock.json')
    (destination / '请先阅读.txt').write_text(
        f'PMX2KK 0.5.5 标准 {kind} 依赖\n新卡不需要 PMX2KK.SourceHeadBridge.dll。\n'
        '已有对应社区插件时请勿重复安装或盲目降级。请退出游戏后补全缺少的组件。\n'
        '包含 ABMX、UncensorSelector、ModBoneImplantor、OverlayMods 等公共依赖。\n'
        '旧卡仍可能依赖旧 DLL；0.5.5 不会自动删除玩家原有文件。\n', encoding='utf-8-sig')
    return destination
