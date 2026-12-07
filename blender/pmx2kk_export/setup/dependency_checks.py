"""Validate extracted binaries before starting either calibration player."""
from pathlib import Path
import zlib
from common import write_json,sha256


def verify_7z(listing,destination):
    destination=Path(destination).resolve();rows=[];record={}
    for line in Path(listing).read_text(encoding='utf8',errors='replace').splitlines()+['']:
        if not line.strip():
            if record.get('CRC') and record.get('Path'):rows.append(record)
            record={}
        elif ' = ' in line:
            key,value=line.split(' = ',1);record[key]=value
    if not rows:raise ValueError('SB3Utility 归档缺少可验证的文件清单')
    for row in rows:
        path=(destination/row['Path']).resolve()
        if not path.is_relative_to(destination):raise ValueError('SB3Utility archive escapes destination')
        if not path.is_file() or path.stat().st_size!=int(row['Size']):raise ValueError('SB3Utility 解压文件缺失或不完整：'+row['Path'])
        crc=0
        with path.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):crc=zlib.crc32(block,crc)
        if crc!=int(row['CRC'],16):raise ValueError('SB3Utility 解压 CRC 校验失败：'+row['Path'])
    return len(rows)


def write_receipt(workspace,config):
    workspace=Path(workspace).resolve();files=[]
    for root in [Path(config['sb3']),workspace/'calibration-game/BepInEx/core',workspace/'calibration-game/BepInEx/plugins']:
        for path in sorted(root.rglob('*')):
            if path.is_file() and (root==Path(config['sb3']) or path.suffix.lower()=='.dll'):
                files.append(dict(path=path.relative_to(workspace).as_posix(),sha256=sha256(path)))
    if not files:raise ValueError('环境没有可验证的依赖文件')
    write_json(workspace/'dependency-receipt.json',dict(schema=1,files=files))
