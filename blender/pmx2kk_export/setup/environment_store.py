"""Keep calibration from different installations and resource revisions separate."""
import hashlib
import json
import os
from pathlib import Path

REQUIRED = ('abdata/chara/oo_base.unity3d', 'abdata/chara/bo_head_00.unity3d',
            'abdata/chara/bo_hair_f_08.unity3d', 'abdata/chara/co_top_10.unity3d',
            'abdata/list/characustom/00.unity3d', 'abdata/studio/mat/00.unity3d') + tuple(
    name for app in ('Koikatu', 'CharaStudio') for name in
    (app + '.exe',) + tuple(app + '_Data/Managed/' + dll for dll in
        ('mscorlib.dll', 'System.dll', 'System.Core.dll', 'UnityEngine.dll',
         'Assembly-CSharp.dll', 'Assembly-CSharp-firstpass.dll')))


def identity(game):
    game = Path(game).resolve()
    rows = []
    try:
        from .game_profile import required_files
    except ImportError:
        from game_profile import required_files
    for relative in required_files(game):
        path = game / relative
        if not path.is_file():
            raise ValueError('KK 安装缺少校准所需文件：' + relative)
        digest = hashlib.sha256()
        with path.open('rb') as incoming:
            for block in iter(lambda: incoming.read(4 * 1024 * 1024), b''):
                digest.update(block)
        rows.append(dict(path=relative, sha256=digest.hexdigest()))
    return dict(schema=3, calibration_policy='native-rest-before-each-sample',
                game=os.path.normcase(str(game)), files=rows)


def select_workspace(root, game, fresh=False):
    record = identity(game)
    key = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:24]
    if fresh:
        import uuid
        key+='-'+uuid.uuid4().hex[:8]
    workspace = Path(root) / 'instances' / key
    workspace.mkdir(parents=True, exist_ok=True)
    manifest = workspace / 'installation.json'
    if manifest.exists() and json.loads(manifest.read_text(encoding='utf8')) != record:
        raise ValueError('校准环境指纹冲突，请使用新的配置目录')
    manifest.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf8')
    return workspace
