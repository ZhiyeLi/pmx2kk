"""Detect the installed game, without using a developer's other installation."""
from pathlib import Path


def resolve_game(game):
    """Accept an install root or a wrapper containing exactly one install."""
    game = Path(game).resolve()
    names = ('Koikatu.exe', 'KoikatsuSunshine.exe')
    if any((game / name).is_file() for name in names):
        detect(game)
        return game
    children = [p for p in game.iterdir() if p.is_dir()
                and any((p / name).is_file() for name in names)] if game.is_dir() else []
    if len(children) != 1:
        raise ValueError('未找到唯一的 KK / KKS 安装，请选择包含 Koikatu.exe 或 KoikatsuSunshine.exe 的目录')
    detect(children[0])
    return children[0].resolve()


def detect(game):
    game = Path(game)
    found = [kind for kind, name in (('KK', 'Koikatu'), ('KKS', 'KoikatsuSunshine'))
             if (game / (name + '.exe')).is_file()]
    if len(found) != 1:
        raise ValueError('请选择仅包含一款游戏的 KK / KKS 根目录（Koikatu.exe 或 KoikatsuSunshine.exe）')
    kind = found[0]
    maker = 'KoikatsuSunshine' if kind == 'KKS' else 'Koikatu'
    return dict(kind=kind, maker=maker, lock='dependencies-kks.lock.json' if kind == 'KKS' else 'dependencies.lock.json',
                hair_bundle='bo_hair_f_00' if kind=='KKS' else 'bo_hair_f_08',
                outfit_bundle='co_top_01' if kind=='KKS' else 'co_top_10')


def required_files(game):
    game = Path(game)
    profile = detect(game)
    templates = (profile['hair_bundle'],profile['outfit_bundle'])
    paths = ['abdata/chara/' + n + '.unity3d' for n in
             ('oo_base', 'bo_head_00', 'ao_head_00') + templates]
    paths += ['abdata/studio/mat/00.unity3d', 'abdata/list/characustom/00.unity3d']
    for app in (profile['maker'], 'CharaStudio'):
        paths.append(app + '.exe')
        managed = app + '_Data/Managed/'
        paths += [managed + n for n in ('mscorlib.dll', 'System.dll', 'System.Core.dll',
                  'UnityEngine.dll', 'Assembly-CSharp.dll', 'Assembly-CSharp-firstpass.dll')]
        if profile['kind'] == 'KKS':
            paths += [p.relative_to(game).as_posix() for p in sorted((Path(game)/managed).glob('UnityEngine.*Module.dll'))]
    if profile['kind'] == 'KKS':
        paths += ['UnityPlayer.dll', 'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll']
    return paths
