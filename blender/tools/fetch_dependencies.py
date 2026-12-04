"""Fetch verified release inputs; run with Python or Blender --python ... -- --sources DIR."""
import argparse,hashlib,json,sys,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];SETUP=ROOT/'pmx2kk_export/setup'

def fetch(url,path,digest):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest:return
    data=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PMX2KK-release-builder'}),timeout=90).read()
    if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Checksum mismatch: '+path.name)
    temporary=path.with_suffix(path.suffix+'.partial');temporary.write_bytes(data);temporary.replace(path)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--sources',type=Path,required=True)
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None;args=parser.parse_args(argv)
    for row in json.loads((SETUP/'dependencies.lock.json').read_text())+json.loads((SETUP/'dependencies-kks.lock.json').read_text()):
        if row['id']!='sb3':fetch(row['url'],SETUP/'packages'/row['name'],row['sha256'])
    fetch('https://www.7-zip.org/a/7zr.exe',SETUP/'packages/7zr.exe','256feca8e274e5da655e2a284fabafd9f554365eb164862089dacd4e8276d282')
    for row in json.loads((SETUP/'source-packages.json').read_text()):fetch(row['url'],args.sources/row['file'],row['sha256'])
    for row in json.loads((SETUP/'native-assets.lock.json').read_text()):fetch(row['url'],SETUP/'packages'/row['name'],row['sha256'])
    (SETUP/'wheels').mkdir(exist_ok=True)
    for row in json.loads((SETUP/'python-wheels.lock.json').read_text()):
        target=SETUP/'wheels'/row['file']
        if row.get('source_file'):
            from source_wheel import build_tpk
            source=args.sources/row['source_file']
            fetch(row['url'],source,row['source_sha256'])
            build_tpk(source,target)
            if hashlib.sha256(target.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Built source wheel checksum mismatch')
        else:fetch(row['url'],target,row['sha256'])
    print('All release inputs verified')

if __name__=='__main__':main()
