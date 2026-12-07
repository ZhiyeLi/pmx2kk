"""Validated, immutable library generations; never overwrite loaded .pyd files."""
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid
from resource_store import extract,installed_files,check_installed
from common import write_json,launch_owned_process,stop_process,release_process_job


def smoke(destination):
    executable=Path(sys.executable)
    if not executable.name.lower().startswith('python'):executable=Path(sys.prefix)/'bin/python.exe'
    if not executable.is_file():raise ValueError('找不到 Blender 自带的 Python，用于验证依赖是否可载入')
    code=('import sys;sys.path.insert(0,'+repr(str(destination))+');'
          'import UnityPy,brotli,_brotli,lz4.block,texture2ddecoder;from PIL import Image;'
          "assert brotli.decompress(brotli.compress(b'pmx2kk-check'))==b'pmx2kk-check';"
          "assert Image.new('RGBA',(2,2)).size==(2,2);print('DEPENDENCIES_IMPORT_OK')")
    process=launch_owned_process([str(executable),'-I','-B','-c',code],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        output=process.communicate(timeout=60)[0].decode('utf8',errors='replace')
        if process.returncode or 'DEPENDENCIES_IMPORT_OK' not in output:raise ValueError('Python 依赖载入校验失败：'+output[-2500:])
    finally:stop_process(process);release_process_job(process)


def ensure(archives,lock_bytes,force=False,notify=lambda message:None,root=None):
    from process_guard import SetupGate
    fingerprint=hashlib.sha256(lock_bytes).hexdigest()[:16]
    root=Path(root) if root is not None else Path(tempfile.gettempdir())/'pmx2kk-libraries'
    root.mkdir(parents=True,exist_ok=True);pointer=root/('active-'+fingerprint+'.json')
    expected=installed_files(archives)
    gate=SetupGate('Local\\PMX2KK.PythonLibraries.'+fingerprint)
    try:
        gate.acquire(notify)
        destination=root/('python-'+fingerprint)
        if pointer.is_file():
            try:
                selected=(root/json.loads(pointer.read_text(encoding='utf8'))['directory']).resolve()
                if selected.parent==root.resolve() and selected.name.startswith('python-'+fingerprint):destination=selected
            except (ValueError,KeyError,TypeError,OSError):pass
        errors=check_installed(destination,expected)
        reason='强制重新部署' if force else ('缺失或损坏 '+str(len(errors))+' 个文件' if errors else '')
        if not force and not errors:
            try:smoke(destination)
            except (ValueError,OSError,subprocess.TimeoutExpired) as exc:reason=str(exc)
        if reason:
            notify('重建 Python 依赖：'+reason)
            destination=root/('python-'+fingerprint+'-'+uuid.uuid4().hex[:10]);destination.mkdir()
            for archive in archives:extract(archive,destination)
            missing=check_installed(destination,expected)
            if missing:raise ValueError('Python 依赖文件校验失败：'+', '.join(missing[:8]))
            smoke(destination)
            write_json(destination/'ready.json',dict(schema=2,files=expected,import_verified=True))
        write_json(pointer,dict(schema=2,directory=destination.name,fingerprint=fingerprint))
    finally:gate.close()
    importlib.invalidate_caches()
    return destination
