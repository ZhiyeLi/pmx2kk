"""Run Blender with empty BLENDER_USER_* directories.
Arguments after --: public ZIP, private JSON (original_game, mmd, source), output.
This installs the ZIP, invokes the real setup operator and exports a character.
"""
import sys,os,json,time,hashlib
from pathlib import Path
import bpy
import numpy as np

args=sys.argv[sys.argv.index('--')+1:]
package=Path(args[0]).resolve();config=json.loads(Path(args[1]).read_text(encoding='utf-8-sig'))
case=Path(args[2]).resolve();case.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.preferences.addon_install(filepath=str(package),overwrite=True)
bpy.ops.preferences.addon_enable(module='pmx2kk_export')
import pmx2kk_export as addon
ROOT=Path(addon.__file__).resolve().parent
assert ROOT != (Path(__file__).resolve().parents[1]/'pmx2kk_export').resolve()
assert tuple(addon.bl_info['version'])==(0,5,4)
if config.get('environment'):
 # Export-only regression may reuse a separately verified local calibration.
 # Omit this option for the full empty-environment setup acceptance test.
 environment=json.loads(Path(config['environment']).read_text(encoding='utf-8-sig'))
 prefs=addon.preferences(bpy.context)
 for key in addon.CONFIG_KEYS:setattr(prefs,key,environment[key])
else:
 assert bpy.ops.pmx2kk_scene.setup_environment(directory=config['original_game'])=={'FINISHED'}
 while addon.setup_ui.TASK:
  addon.setup_ui.poll();time.sleep(1)
 assert addon.setup_ui.LAST['phase']=='complete',addon.setup_ui.LAST
assert not addon.dependency_errors(addon.configuration(bpy.context))
(case/'setup-result.json').write_text(json.dumps(dict(reused_environment=bool(config.get('environment')),status=addon.setup_ui.LAST),ensure_ascii=False,indent=2),encoding='utf8')
sys.path.insert(0,str(ROOT/'engine'))
from worker import enable_mmd
enable_mmd(config['mmd'])
bpy.ops.mmd_tools.import_model(filepath=config['source'],scale=.08)
arm=next(o for o in bpy.data.objects if o.type=='ARMATURE')
arm.pmx2kk_character.display_name=config.get('name','Scene test')
arm.pmx2kk_character.face_skin_match=config.get('face_skin_match',False)
arm.hide_set(False);arm.select_set(True);bpy.context.view_layer.objects.active=arm
meshes=[o for o in bpy.data.objects if o.type=='MESH' and o.find_armature()==arm and getattr(o,'mmd_type','NONE') not in {'RIGID_BODY','JOINT'}]
material_notes=[]
for mat in bpy.data.materials:
 if mat.node_tree:
  material_notes.append(dict(name=mat.name,nodes=[dict(name=n.name,type=n.type,inputs=[s.name for s in n.inputs]) for n in mat.node_tree.nodes]))
(case/'materials.json').write_text(json.dumps(material_notes,ensure_ascii=False,indent=2),encoding='utf8')
def state():
 h=hashlib.sha256()
 details={}
 for obj in sorted(bpy.data.objects,key=lambda o:o.name):
  details[obj.name]=repr((obj.name,obj.type,list(map(list,obj.matrix_world)),obj.select_get(),obj.hide_get()))
  h.update(details[obj.name].encode())
  if obj.type=='MESH':
   q=np.empty(len(obj.data.vertices)*3,dtype=np.float32);obj.data.vertices.foreach_get('co',q);h.update(q.tobytes())
   if obj.data.shape_keys:
    for k in obj.data.shape_keys.key_blocks:h.update(repr((k.name,k.value)).encode())
 for image in bpy.data.images:
  if image.has_data:
   values=np.array(image.pixels[:],dtype=np.float32).tobytes();h.update(values);details['image:'+image.name]=hashlib.sha256(values).hexdigest()
 h.update(repr((bpy.data.filepath,bpy.context.mode,bpy.context.view_layer.objects.active.name)).encode())
 return h.hexdigest(),details
bpy.context.view_layer.update()
# Reading a lazy image buffer is cache population, not an authoring edit.
# Prime the used buffers before the before/after comparison.
from pmx2kk_export.scene_capture import material_spec
for obj in meshes:
 for material in obj.data.materials:
  spec,image=material_spec(material)
  if image:_=image.pixels[0]
before=state()

target=case/'Character.zipmod'
task=addon.begin_export(bpy.context,target)
after=state()
(case/'state-diff.json').write_text(json.dumps({k:[before[1].get(k),after[1].get(k)] for k in before[1].keys()|after[1].keys() if before[1].get(k)!=after[1].get(k)},ensure_ascii=False,indent=2),encoding='utf8')
assert before==after,'capture modified live state'
(case/'capture-check.json').write_text(json.dumps(dict(before=before[0],after=after[0],task=str(task))),encoding='utf8')
while addon.JOBS:
 addon.poll_jobs();time.sleep(1)
(case/'result.json').write_text(json.dumps(addon.LAST,ensure_ascii=False,indent=2),encoding='utf8')
assert addon.LAST.get('phase')=='complete',addon.LAST
# A fresh Maker card has stock back hair; the public output must not depend on
# a community no-hair mod or retain that hairstyle.
import zipfile,csv,io
from card import read_card,Reader,unpack,UAR
card=read_card(case/'Character.png');custom=Reader(card['blocks']['Custom']);custom.blob();custom.blob();hair=unpack(custom.blob())
ext=unpack(card['blocks']['KKEx']);refs=[unpack(x) for x in ext[UAR][1]['info']]
back=next(x for x in refs if x['Property']=='ChaFileHair.HairBack')
assert back['CategoryNo']==101 and back['Slot']==hair['parts'][0]['id']
with zipfile.ZipFile(target) as archive:
    entry=next(x for x in archive.namelist() if x.endswith('/hair-back-empty.csv'))
    rows=list(csv.DictReader(io.StringIO(archive.read(entry).decode().split('\n',3)[3])))
    assert len(rows)==1 and rows[0]['MainData']==''
    entry=next(x for x in archive.namelist() if x.endswith('/hair.csv'))
    rows=list(csv.DictReader(io.StringIO(archive.read(entry).decode().split('\n',3)[3])))
    assert len(rows)==1 and rows[0]['MainData']==''
    assert any(x.endswith('/hair_accessory.unity3d') for x in archive.namelist())
for index,data in enumerate(unpack(card['blocks']['Coordinate'])):
    coordinate=Reader(data);coordinate.blob();accessories=unpack(coordinate.blob())
    slot=accessories['parts'][0]
    assert slot['type']==122 and slot['parentKey']=='a_n_headtop'
    assert slot['addMove'][:2]==[2,3]
    ref=next(x for x in refs if x['Property']=='outfit%d.accessory0.id'%index)
    assert ref['CategoryNo']==122 and ref['Slot']==slot['id']

bpy.ops.preferences.addon_disable(module='pmx2kk_export')
print('SCENE_EXPORT_SMOKE_PASSED',str(task),flush=True)
