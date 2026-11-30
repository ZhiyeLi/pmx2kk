"""Build public packages with pinned open dependencies, never local game assets."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
VERSION = '0.4.8'
RUNTIME = '0.3.16'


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
    parser.add_argument('--sources', type=Path, required=True, help='Downloaded upstream source archives')
    args = parser.parse_args()
    if args.runtime and not args.runtime.is_file():
        parser.error('--runtime must point to the compiled DLL')
    output = ROOT/'output'
    output.mkdir(exist_ok=True)
    files = sorted(p for p in (ROOT/'pmx2kk_export').rglob('*') if p.is_file()
                   and '__pycache__' not in p.parts and p.suffix != '.pyc' and p.name != 'local-settings.json')
    setup = ROOT/'pmx2kk_export/setup'
    dependencies = json.loads((setup/'dependencies.lock.json').read_text())
    packages = {r['name']:r['sha256'] for r in dependencies if r['id'] != 'sb3'}
    packages['7zr.exe'] = '256feca8e274e5da655e2a284fabafd9f554365eb164862089dacd4e8276d282'
    for name, sha in packages.items():
        if digest(setup/'packages'/name) != sha:raise RuntimeError('Dependency checksum mismatch: '+name)
    unexpected = [p for p in files if not (p.parent == setup/'packages' and p.name in packages)
                  and p.suffix not in {'.py', '.cs', '.ps1', '.json', '.txt'} and p.name != 'LICENSE']
    if unexpected:
        raise RuntimeError('Unexpected package files: ' + ', '.join(p.name for p in unexpected))
    addon = output/f'PMX2KK-Blender-{VERSION}.zip'
    with zipfile.ZipFile(addon, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            add(archive, path.relative_to(ROOT).as_posix(), path.read_bytes())
        for source, target in [('README.txt', 'README.txt'), ('CHANGELOG.txt', 'CHANGELOG.txt'), ('docs/CORE-BOUNDARY.txt', 'CORE-BOUNDARY.txt'), ('environment.example.json', 'environment.example.json')]:
            add(archive, 'pmx2kk_export/'+target, (ROOT/source).read_text(encoding='utf8').encode('utf8'))
        add(archive, 'pmx2kk_export/SETUP.md', (REPO/('docs/SETUP-v'+VERSION+'.md')).read_text(encoding='utf8').encode('utf8'))
        notices(archive, 'pmx2kk_export/')
    artifacts = [addon]
    if args.runtime:
        runtime = output/f'PMX2KK-KK-Dependencies-{VERSION}.zip'
        with zipfile.ZipFile(runtime, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for row in dependencies:
                if row['id']=='sb3':continue
                with zipfile.ZipFile(setup/'packages'/row['name']) as dependency:
                    if row['id']=='litjson':add(archive,'BepInEx/plugins/LitJSON.dll',dependency.read('lib/net20/LitJSON.dll'))
                    else:
                        for name in dependency.namelist():
                            if not name.endswith('/'):add(archive,name,dependency.read(name))
            add(archive, 'BepInEx/plugins/PMX2KK.SourceHeadBridge.dll', args.runtime.read_bytes())
            add(archive, 'README.txt', ('PMX2KK KK Runtime '+RUNTIME+'\n\n'
                '退出 KK / CharaStudio，将本压缩包内容复制到原版 KK 根目录。\n'
                '包含 BepInEx、BepisPlugins、KKAPI、ABMX、ResourceRedirector、ConfigurationManager、LitJSON。\n'
                '已有 mod 环境请先备份，避免同一插件在不同子目录保留两份。\n'
                '本次表情修复需要用 0.4.8 重新导出 PNG / zipmod；仅更新运行时 DLL 不会修复旧资源。\n'
                '本包不包含游戏程序集、校准数据或角色资产。第三方许可见 licenses 与说明。\n'
                '物理为近似实现；大幅姿势下仍可能有衣料拉扯及局部碰撞形变。\n'
                '源码和完整说明：https://github.com/ZhiyeLi/pmx2kk/releases/tag/v'+VERSION+'\n').encode('utf8'))
            for path in (setup/'licenses').glob('*'):add(archive,'licenses/'+path.name,path.read_bytes())
            notices(archive, '')
        artifacts.append(runtime)
    sources = output/f'PMX2KK-Dependency-Sources-{VERSION}.zip'
    with zipfile.ZipFile(sources,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for row in json.loads((setup/'source-packages.json').read_text()):
            path=args.sources/row['file']
            if digest(path)!=row['sha256']:raise RuntimeError('Upstream source checksum mismatch: '+row['file'])
            add(archive,row['file'],path.read_bytes())
        add(archive,'source-packages.json',(setup/'source-packages.json').read_bytes())
        for path in (setup/'licenses').glob('*'):add(archive,'licenses/'+path.name,path.read_bytes())
        notices(archive,'')
    artifacts.append(sources)
    (output/'SHA256SUMS.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in artifacts), encoding='ascii')
    (output/'source-manifest.json').write_text(json.dumps({p.relative_to(ROOT).as_posix():digest(p) for p in files}, indent=2)+'\n', encoding='utf8')
    for artifact in artifacts:
        print(artifact.name, artifact.stat().st_size, digest(artifact))


if __name__ == '__main__':
    main()
