"""Verified dependency acquisition. A failed fetch never replaces a good file."""
import hashlib
import http.client
from pathlib import Path
import tempfile
import time
import urllib.request
import uuid
import zipfile

DOWNLOAD_RETRIES = 3  # Initial request plus three retries.


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def valid(path,digest):
    try:return Path(path).is_file() and sha(path)==digest
    except OSError:return False


def cache_root():
    return Path(tempfile.gettempdir())/'pmx2kk-downloads'


def download(row,path,force=False,notify=lambda message:None):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if not force and valid(path,row['sha256']):return path
    name=row.get('file',row['name']);last=None
    for attempt in range(DOWNLOAD_RETRIES+1):
        part=path.with_name(path.name+'.'+uuid.uuid4().hex+'.partial')
        try:
            notify(('下载 ' if attempt==0 else '重试 %d/%d：'%(attempt,DOWNLOAD_RETRIES))+name)
            request=urllib.request.Request(row['url'],headers={'User-Agent':'PMX2KK-Setup/0.5.5'})
            with urllib.request.urlopen(request,timeout=30) as response,part.open('xb') as output:
                for block in iter(lambda:response.read(1024*1024),b''):output.write(block)
            if not valid(part,row['sha256']):raise ValueError('SHA-256 校验失败')
            part.replace(path);return path
        except (OSError,ValueError,http.client.HTTPException) as exc:
            last=exc
            if attempt<DOWNLOAD_RETRIES:time.sleep(min(attempt+1,3))
        finally:
            if part.exists():part.unlink()
    raise RuntimeError('依赖下载失败：%s；首次请求及 %d 次重试均失败。%s'%(name,DOWNLOAD_RETRIES,last)) from last


def obtain(row,bundled,cache=None,force=False,notify=lambda message:None):
    """Always hash shipped inputs; repair missing/damaged inputs in a writable cache."""
    name=row.get('file',row['name']);notify('校验依赖：'+name)
    if valid(bundled,row['sha256']):return Path(bundled)
    cache=Path(cache) if cache is not None else cache_root()
    path=cache/name
    if not force and valid(path,row['sha256']):return path
    if row.get('source_file'):
        # This lock entry describes a reproducible wheel built from an sdist,
        # not a wheel served at its URL. Verify both archives independently.
        from source_wheel import build_tpk
        source_row=dict(row,name=row['source_file'],file=row['source_file'],sha256=row['source_sha256'])
        source=download(source_row,cache/row['source_file'],force=force,notify=notify)
        temporary=path.with_name(path.name+'.'+uuid.uuid4().hex+'.partial')
        try:
            build_tpk(source,temporary)
            if not valid(temporary,row['sha256']):raise ValueError('重建 Python 依赖校验失败：'+name)
            temporary.replace(path)
        finally:
            if temporary.exists():temporary.unlink()
        return path
    return download(row,path,force=force,notify=notify)


def archive_entries(archive,destination):
    destination=Path(destination).resolve();entries=[]
    for entry in archive.infolist():
        target=(destination/entry.filename).resolve()
        if not target.is_relative_to(destination):raise ValueError('Archive path escapes destination')
        if (entry.external_attr>>16)&0o170000==0o120000:raise ValueError('Archive symlink refused')
        if not entry.is_dir():entries.append((entry,target))
    return entries


def extract(path,destination):
    with zipfile.ZipFile(path) as archive:
        entries=archive_entries(archive,destination)
        for entry,target in entries:
            data=archive.read(entry);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
            if target.stat().st_size!=len(data) or sha(target)!=hashlib.sha256(data).hexdigest():
                raise ValueError('解压后依赖校验失败：'+str(target))


def installed_files(archives):
    """Derive expectations from verified archives, never from ready.json."""
    result={}
    for path in archives:
        with zipfile.ZipFile(path) as z:
            for entry,_ in archive_entries(z,Path(tempfile.gettempdir())/'pmx2kk-manifest-root'):
                data=z.read(entry);record=dict(size=len(data),sha256=hashlib.sha256(data).hexdigest())
                name=entry.filename.replace('\\','/')
                if name in result and result[name]!=record:raise ValueError('依赖包存在冲突文件：'+name)
                result[name]=record
    return result


def check_installed(destination,expected):
    destination=Path(destination).resolve();errors=[]
    for name,row in expected.items():
        path=(destination/name).resolve()
        if not path.is_relative_to(destination):raise ValueError('Dependency manifest escapes destination')
        if not valid(path,row['sha256']):errors.append(name)
    if destination.is_dir():
        for path in destination.rglob('*'):
            if path.suffix.lower() in ('.py','.pyd','.dll') and '__pycache__' not in path.parts and path.relative_to(destination).as_posix() not in expected:
                errors.append('unexpected:'+path.relative_to(destination).as_posix())
    return errors
