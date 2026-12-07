"""Build 0.5.5 with pinned public dependencies and no player PMX2KK DLL."""
import argparse,hashlib,json,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];REPO=ROOT.parent;VERSION='0.5.5'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def add(z,name,data):
 i=zipfile.ZipInfo(name,date_time=(2026,12,7,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100644<<16;z.writestr(i,data)
def notices(z,prefix):
 for name in ['LICENSE','THIRD_PARTY_NOTICES.md','licenses/Apache-2.0.txt']:add(z,prefix+name,(REPO/name).read_bytes())
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sources',type=Path,required=True);a=p.parse_args()
 output=ROOT/'output';output.mkdir(exist_ok=True);setup=ROOT/'pmx2kk_export/setup'
 dependencies=json.loads((setup/'dependencies.lock.json').read_text());wheels=json.loads((setup/'python-wheels.lock.json').read_text());assets=json.loads((setup/'native-assets.lock.json').read_text())
 kks_dependencies=json.loads((setup/'dependencies-kks.lock.json').read_text())
 packages={r['name']:r['sha256'] for r in dependencies+kks_dependencies if r['id']!='sb3'}
 packages.update({r['name']:r['sha256'] for r in assets});packages['7zr.exe']='256feca8e274e5da655e2a284fabafd9f554365eb164862089dacd4e8276d282'
 for name,sha in packages.items():assert digest(setup/'packages'/name)==sha,name
 wheel_hashes={r['file']:r['sha256'] for r in wheels}
 for name,sha in wheel_hashes.items():assert digest(setup/'wheels'/name)==sha,name
 template=ROOT/'pmx2kk_export/engine/native_bake/templates/sac_roastie2.npz'
 template_meta=json.loads(template.with_suffix('.json').read_text(encoding='utf8'))
 assert digest(template)==template_meta['template_sha256'],'Body template checksum mismatch'
 files=sorted(f for f in (ROOT/'pmx2kk_export').rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.suffix!='.pyc' and f.name not in {'local-settings.json','.gitignore'})
 for f in files:
  allowed=(f.parent==setup/'packages' and f.name in packages) or (f.parent==setup/'wheels' and f.name in wheel_hashes) or f==template
  if not allowed and f.suffix not in {'.py','.cs','.ps1','.json','.txt','.md'} and f.name!='LICENSE':raise ValueError('Unexpected package file: '+str(f))
 addon=output/f'PMX2KK-Blender-{VERSION}.zip'
 with zipfile.ZipFile(addon,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for f in files:add(z,f.relative_to(ROOT).as_posix(),f.read_bytes())
  for name,target in [('README.txt','README.txt'),('CHANGELOG.txt','CHANGELOG.txt'),('docs/CORE-BOUNDARY.txt','CORE-BOUNDARY.txt'),('environment.example.json','environment.example.json')]:add(z,'pmx2kk_export/'+target,(ROOT/name).read_bytes())
  add(z,'pmx2kk_export/SETUP.md',(REPO/'docs/SETUP-v0.5.5.md').read_bytes());notices(z,'pmx2kk_export/')
 dependency_outputs=[]
 for kind,dependencies,lockname in [('KK',dependencies,'dependencies.lock.json'),('KKS',kks_dependencies,'dependencies-kks.lock.json')]:
  deps=output/f'PMX2KK-{kind}-Dependencies-{VERSION}.zip'
  with zipfile.ZipFile(deps,'w',compression=zipfile.ZIP_DEFLATED) as z:
   names=set()
   for row in dependencies:
    if row['id']=='sb3':continue
    with zipfile.ZipFile(setup/'packages'/row['name']) as source:
     entries=[('lib/net20/LitJSON.dll','BepInEx/plugins/LitJSON.dll')] if row['id']=='litjson' else [(n,n) for n in source.namelist() if not n.endswith('/')]
     for src,dst in entries:
      if dst in names:raise ValueError('Dependency archive collision: '+dst)
      names.add(dst);add(z,dst,source.read(src))
   add(z,'README-0.5.5.txt',(f'目标游戏：{kind}；仅安装到对应游戏。\n'+'PMX2KK 0.5.5 公共依赖\n新卡仅需 PNG + zipmod 和这些标准社区插件，不含自有 PMX2KK 运行库。身体版需同时安装主 zipmod 与 -KKBody.zipmod。\n退出 KK/Studio 后安装缺少的组件；已有同名插件不要重复装入其他子目录，不要盲目降级。\n旧卡仍可能需要旧 DLL，0.5.5 不会自动删除它。KK 依赖包不能装入 KKS。\n版本、源码、许可见附带清单。\n').encode('utf8'))
   add(z,'dependencies.lock.json',(setup/lockname).read_bytes())
   for f in (setup/'licenses').glob('*'):add(z,'licenses/'+f.name,f.read_bytes())
   notices(z,'')
  dependency_outputs.append(deps)
 sources=output/f'PMX2KK-Dependency-Sources-{VERSION}.zip'
 with zipfile.ZipFile(sources,'w',compression=zipfile.ZIP_DEFLATED) as z:
  for row in json.loads((setup/'source-packages.json').read_text()):
   f=a.sources/row['file'];assert digest(f)==row['sha256'],f;add(z,row['file'],f.read_bytes())
  add(z,'source-packages.json',(setup/'source-packages.json').read_bytes())
  add(z,'python-wheels.lock.json',(setup/'python-wheels.lock.json').read_bytes())
  for f in (setup/'licenses').glob('*'):add(z,'licenses/'+f.name,f.read_bytes())
  notices(z,'')
 artifacts=[addon,*dependency_outputs,sources]
 (output/'SHA256SUMS.txt').write_text(''.join(f'{digest(f)}  {f.name}\n' for f in artifacts),encoding='ascii')
 with zipfile.ZipFile(addon) as z:manifest={name:hashlib.sha256(z.read(name)).hexdigest() for name in z.namelist()}
 (output/'source-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 for f in artifacts:print(f.name,f.stat().st_size,digest(f))
if __name__=='__main__':main()
