import json,zipfile,sys,xml.etree.ElementTree as ET,shutil,hashlib
from pathlib import Path
from card import read_card,write_card,unpack,pack
from common import VERSION
def package(base):
 B=Path(base)
 spec=json.loads((B/'assets/assets.json').read_text());key=spec['key'];root=B/'assets/package';out=B/'output';out.mkdir(exist_ok=True)
 import UnityPy
 newkey=key+'n51'
 def bundle_bytes(path):
  env=UnityPy.load(str(path))
  for obj in env.objects:
   if obj.type.name=='TextAsset' and obj.read().m_Name.startswith('pmx2kk_runtime'):
    tree=obj.read_typetree();tree['m_Script']=json.dumps(dict(schema=3,version=VERSION,custom_runtime_required=False));obj.save_typetree(tree)
   if obj.type.name=='AssetBundle':
    tree=obj.read_typetree()
    for field in ('m_Name','m_AssetBundleName'):tree[field]=tree[field].replace('/'+key+'/', '/'+newkey+'/')
    obj.save_typetree(tree)
  # Distinct file names as well as mod GUIDs are required for co-installation.
  for name,file in list(env.file.files.items()):
   renamed='CAB-'+hashlib.sha256((guid+':'+path.name+':'+name).encode()).hexdigest()[:32]
   del env.file.files[name];env.file.files[renamed]=file;file.name=renamed
  return env.file.save()
 manifest=ET.parse(root/'manifest.xml');el=manifest.getroot();old=el.findtext('guid').split('.native051')[0];guid=old+'.native051';el.find('guid').text=guid;el.find('name').text=el.findtext('name').split(' No custom runtime')[0]+' No custom runtime '+VERSION;el.find('version').text=VERSION
 for prev in list(el.findall('KK_UncensorSelector')):el.remove(prev)
 us=ET.SubElement(el,'KK_UncensorSelector');body=ET.SubElement(us,'body')
 bodyguid=guid+'.body'
 for tag,value in [('guid',bodyguid),('displayName','PMX2KK fitted body (native baked)'),('sex','Female'),('allowRandom','False')]:ET.SubElement(body,tag).text=value
 oo=ET.SubElement(body,'oo_base');ET.SubElement(oo,'file').text='chara/pmx2kk/'+newkey+'/body.unity3d';ET.SubElement(oo,'asset').text='p_cf_body_00'
 manifest.write(root/'manifest.xml',encoding='utf-8',xml_declaration=True)
 c=read_card(B/('collision-card.png' if (B/'collision-card.png').exists() else 'corrected.png'));ext=unpack(c['blocks']['KKEx'])
 refs=[]
 for raw in ext['com.bepis.sideloader.universalautoresolver'][1]['info']:
  row=unpack(raw)
  if row['ModID']==old or row['ModID']==guid:row['ModID']=guid
  refs.append(pack(row))
 ext['com.bepis.sideloader.universalautoresolver'][1]['info']=refs
 ext['com.deathweasel.bepinex.uncensorselector']=[2,dict(BodyGUID=bodyguid,PenisGUID=None,BallsGUID=None,DisplayPenis=False,DisplayBalls=False)]
 c['blocks']['KKEx']=pack(ext)
 if (B/'assets/editing.json').exists():
  from .editing import card_and_list
  card_and_list(c,root,key,guid)
 write_card(c,out/'Character.png')
 with zipfile.ZipFile(out/'Character.zipmod','w',zipfile.ZIP_DEFLATED,6) as z:
  for f in root.rglob('*'):
   if f.is_file():
    assert f.suffix.lower()!='.dll'
    name=f.relative_to(root).as_posix().replace('/'+key+'/', '/'+newkey+'/')
    data=bundle_bytes(f) if f.suffix=='.unity3d' else f.read_bytes()
    if f.name=='CONVERSION.txt':data=('PMX2KK '+VERSION+': original KK-format PNG. Asset bundles target the game selected for conversion. No PMX2KK runtime DLL. Requires the target game variants of ABMX, ModBoneImplantor and UncensorSelector. Source permissions apply.\nHair: accessory slot 1, full source hairstyle. Face textures: optional Material Editor (Face), PMX2KK_face_* materials, MainTex. Original source UVs are preserved; default KK makeup/eye UVs are not interchangeable.\n').encode()
    if f.suffix=='.csv':data=data.replace(('/'+key+'/').encode(),('/'+newkey+'/').encode())
    z.writestr(name,data)
 return [out/'Character.zipmod',out/'Character.png']
