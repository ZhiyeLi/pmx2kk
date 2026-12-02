"""Reproducible wheel for a pure-Python sdist without upstream wheels."""
import base64,csv,hashlib,io,tarfile,zipfile
from pathlib import Path

def build_tpk(source,output):
    entries={};prefix='tpk_ar-0.2.4/'
    with tarfile.open(source,'r:gz') as tar:
        for item in tar.getmembers():
            if not item.isfile():continue
            name=item.name.removeprefix(prefix)
            if name.startswith('tpk_ar/') and name.endswith('.py') and '..' not in Path(name).parts:entries[name]=tar.extractfile(item).read()
            elif name=='PKG-INFO':entries['tpk_ar-0.2.4.dist-info/METADATA']=tar.extractfile(item).read()
            elif name.lower()=='license':entries['tpk_ar-0.2.4.dist-info/licenses/LICENSE']=tar.extractfile(item).read()
    if not any(n.startswith('tpk_ar/') for n in entries):raise ValueError('Missing tpk_ar source')
    entries['tpk_ar-0.2.4.dist-info/WHEEL']=b'Wheel-Version: 1.0\nGenerator: pmx2kk-source-wheel\nRoot-Is-Purelib: true\nTag: py3-none-any\n'
    record=io.StringIO();writer=csv.writer(record,lineterminator='\n')
    for name,b in sorted(entries.items()):writer.writerow([name,'sha256='+base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip('='),len(b)])
    writer.writerow(['tpk_ar-0.2.4.dist-info/RECORD','','']);entries['tpk_ar-0.2.4.dist-info/RECORD']=record.getvalue().encode()
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
        for name,b in sorted(entries.items()):
            info=zipfile.ZipInfo(name,(2026,12,2,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,b)
