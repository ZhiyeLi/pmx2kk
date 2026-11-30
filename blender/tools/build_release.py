"""Build public asset-free packages. No local environment is bundled."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
VERSION = '0.4.5'
RUNTIME = '0.3.15'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def add(archive, name, content):
    info = zipfile.ZipInfo(name, date_time=(2026, 11, 30, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, content)


def notices(archive, prefix):
    for source, target in [('LICENSE', 'LICENSE'), ('THIRD_PARTY_NOTICES.md', 'THIRD_PARTY_NOTICES.md'),
                           ('licenses/Apache-2.0.txt', 'licenses/Apache-2.0.txt')]:
        add(archive, prefix + target, (REPO/source).read_text(encoding='utf8').encode('utf8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, help='Already compiled project DLL; no game dependencies are included')
    args = parser.parse_args()
    if args.runtime and not args.runtime.is_file():
        parser.error('--runtime must point to the compiled DLL')
    output = ROOT/'output'
    output.mkdir(exist_ok=True)
    files = sorted(p for p in (ROOT/'pmx2kk_export').rglob('*') if p.is_file()
                   and '__pycache__' not in p.parts and p.suffix != '.pyc' and p.name != 'local-settings.json')
    unexpected = [p for p in files if p.suffix not in {'.py', '.cs', '.ps1', '.json', '.txt'} and p.name != 'LICENSE']
    if unexpected:
        raise RuntimeError('Unexpected package files: ' + ', '.join(p.name for p in unexpected))
    addon = output/f'PMX2KK-Blender-{VERSION}.zip'
    with zipfile.ZipFile(addon, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            add(archive, path.relative_to(ROOT).as_posix(), path.read_bytes())
        for source, target in [('README.txt', 'README.txt'), ('CHANGELOG.txt', 'CHANGELOG.txt'), ('docs/CORE-BOUNDARY.txt', 'CORE-BOUNDARY.txt'), ('environment.example.json', 'environment.example.json')]:
            add(archive, 'pmx2kk_export/'+target, (ROOT/source).read_text(encoding='utf8').encode('utf8'))
        add(archive, 'pmx2kk_export/SETUP.md', (REPO/'docs/SETUP-v0.4.5.md').read_text(encoding='utf8').encode('utf8'))
        notices(archive, 'pmx2kk_export/')
    artifacts = [addon]
    if args.runtime:
        runtime = output/f'PMX2KK-Runtime-{RUNTIME}.zip'
        with zipfile.ZipFile(runtime, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            add(archive, 'PMX2KK.SourceHeadBridge.dll', args.runtime.read_bytes())
            add(archive, 'README.txt', ('PMX2KK KK Runtime '+RUNTIME+'\n\n'
                '退出 KK / CharaStudio，将 DLL 放入 KK/BepInEx/plugins。\n'
                '请备份旧 DLL，并确认所有子目录中仅保留一份本插件，然后重启游戏。\n'
                '近期版本生成的已有 PNG / zipmod 无需重新导出即可应用本次修复。\n'
                '需要原版 KK 及 BepInEx、KKAPI、ABMX、Harmony、LitJSON 等匹配依赖。\n'
                '本包不包含这些依赖、不包含游戏程序集或角色资产。\n'
                '物理为近似实现；大幅姿势下仍可能有衣料拉扯及局部碰撞形变。\n'
                '源码和完整说明：https://github.com/ZhiyeLi/pmx2kk/releases/tag/v0.4.5\n').encode('utf8'))
            notices(archive, '')
        artifacts.append(runtime)
    (output/'SHA256SUMS.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in artifacts), encoding='ascii')
    (output/'source-manifest.json').write_text(json.dumps({p.relative_to(ROOT).as_posix():digest(p) for p in files}, indent=2)+'\n', encoding='utf8')
    for artifact in artifacts:
        print(artifact.name, artifact.stat().st_size, digest(artifact))


if __name__ == '__main__':
    main()
