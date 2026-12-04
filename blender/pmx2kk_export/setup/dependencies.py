"""Pinned public dependencies, installed only into an owned workspace."""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _helpers():
    # Also used by the standalone worker, where the add-on is not imported.
    import importlib.util
    sys.path.insert(0, str(HERE))
    name = '_pmx2kk_setup_dependencies_worker'
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, HERE / 'worker.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    module = sys.modules[name]
    return module.download, module.extract, module.sha


def game_dependencies(workspace, kind='KK'):
    download, extract, sha = _helpers()
    workspace = Path(workspace)
    destination = workspace / 'dependencies'
    destination.mkdir(parents=True, exist_ok=True)
    for row in json.loads((HERE / ('dependencies-kks.lock.json' if kind=='KKS' else 'dependencies.lock.json')).read_text()):
        if row['id'] == 'sb3':
            continue
        path = HERE / 'packages' / row['name']
        if not path.is_file():
            path = download(row, workspace / 'downloads' / row['name'])
        if sha(path) != row['sha256']:
            raise ValueError('Bundled dependency checksum mismatch: ' + row['name'])
        if row['id'] == 'litjson':
            import zipfile
            with zipfile.ZipFile(path) as z:
                output = destination / 'BepInEx/plugins/LitJSON.dll'
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(z.read('lib/net20/LitJSON.dll'))
        else:
            extract(path, destination)
    return destination


def python_dependencies(workspace):
    """Use shipped wheels without pip, admin rights or an external Python."""
    if sys.version_info[:2] != (3, 11) or sys.platform != 'win32':
        raise ValueError('0.5.2 的资源烘焙支持 Windows x64 / Blender 4.5 的 Python 3.11')
    _, extract, sha = _helpers()
    lock = HERE / 'python-wheels.lock.json'
    fingerprint = hashlib.sha256(lock.read_bytes()).hexdigest()[:16]
    # Blender's Windows manifest does not enable long paths for every native
    # extension. This is a pinned library cache only, never game calibration.
    # Keep it outside per-export cleanup: loaded .pyd files are locked on Windows.
    destination = Path(tempfile.gettempdir()) / 'pmx2kk-libraries' / ('python-' + fingerprint)
    marker = destination / 'ready.json'
    rows = json.loads(lock.read_text())
    for row in rows:
        wheel = HERE / 'wheels' / row['file']
        if not wheel.is_file() or sha(wheel) != row['sha256']:
            raise ValueError('插件安装包缺少或损坏资源依赖：' + row['file'])
    from process_guard import SetupGate
    gate=SetupGate('Local\\PMX2KK.PythonLibraries.'+fingerprint)
    try:
        gate.acquire(lambda message:None)
        if not marker.exists():
            destination.mkdir(parents=True, exist_ok=True)
            for row in rows:
                extract(HERE / 'wheels' / row['file'], destination)
            marker.write_text(json.dumps(rows), encoding='utf8')
    finally:gate.close()
    sys.path.insert(0, str(destination))
    import UnityPy
    return destination


def implant_template():
    row = json.loads((HERE / 'native-assets.lock.json').read_text())[0]
    path = HERE / 'packages' / row['name']
    if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
        raise ValueError('Bone implant template checksum mismatch')
    return path


def public_delivery(workspace, prepared=None, kind='KK'):
    """Build the current public-only handoff even when upgrading an old setup."""
    import shutil
    workspace = Path(workspace)
    source = Path(prepared) if prepared else game_dependencies(workspace / ('public-dependency-cache051-'+kind),kind)
    destination = workspace / (kind+'-Dependencies-0.5.2')
    shutil.copytree(source, destination, dirs_exist_ok=True)
    shutil.copytree(HERE / 'licenses', destination / 'licenses', dirs_exist_ok=True)
    shutil.copy2(HERE / ('dependencies-kks.lock.json' if kind=='KKS' else 'dependencies.lock.json'), destination / 'dependencies.lock.json')
    (destination / '请先阅读.txt').write_text(
        f'PMX2KK 0.5.2 标准 {kind} 依赖\n新卡不需要 PMX2KK.SourceHeadBridge.dll。\n'
        '已有对应社区插件时请勿重复安装或盲目降级。请退出游戏后补全缺少的组件。\n'
        '包含 ABMX、UncensorSelector、ModBoneImplantor、OverlayMods 等公共依赖。\n'
        '旧卡仍可能依赖旧 DLL；0.5.2 不会自动删除玩家原有文件。\n', encoding='utf-8-sig')
    return destination
