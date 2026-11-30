"""Read-only PMX library screening with the same routing rules as the addon.

Run using a Python with NumPy (or Blender's Python):
  source_inventory.py ROOT --mmd MMD_TOOLS_DIRECTORY --output REPORT.json
This is preflight, not Blender conversion or runtime/appearance acceptance.
"""
from pathlib import Path
import argparse,importlib.util,logging,numpy as np
if __package__:
 from .core import map_bones,fingerprint,write_json
 from .source_semantics import eye_mapping
 from .preflight import decide_parts
 from .source_morphs import target_morph,resolve
 from .assets import resolve_texture
else:
 from core import map_bones,fingerprint,write_json
 from source_semantics import eye_mapping
 from preflight import decide_parts
 from source_morphs import target_morph,resolve
 from assets import resolve_texture

def inspect_model(path,reader):
 m=reader.load(str(path));bones=[dict(name=b.name,original=b.name_e,parent=m.bones[b.parent].name if b.parent>=0 else None) for b in m.bones];mapping,anchors,missing=map_bones(bones);parents={b['name']:b['parent'] for b in bones};roots,eyes,eye_issues=eye_mapping(bones)
 head=[];unmapped=[];eye=[]
 for v in m.vertices:
  w=v.weight;weights=[1.] if w.type==0 else [w.weights[0],1-w.weights[0]] if w.type==1 else list(w.weights) if w.type==2 else [w.weights.weight,1-w.weights.weight];h=bad=e=0.
  for bid,weight in zip(w.bones,weights):
   if weight<1e-7:continue
   n=m.bones[bid].name if bid>=0 else None;e+=weight if n in eyes else 0.;seen=set()
   while n not in mapping and n in parents and n not in seen:seen.add(n);n=parents[n]
   if n in mapping:h+=weight if mapping[n]=='cf_j_head' else 0.
   else:bad+=weight
  head.append(h);unmapped.append(bad);eye.append(e)
 head=np.array(head);unmapped=np.array(unmapped);eye=np.array(eye);position=np.array([v.co for v in m.vertices]);tri=np.array(m.faces);active=np.zeros(len(position),bool)
 groups={x.name:[(m.morphs[o.morph].name,float(o.factor)) for o in x.offsets] for x in m.morphs if x.type_index()==0};available={x.name:x for x in m.morphs if x.type_index()==1};all_names=set(available)|set(groups)
 channels=['eye_face.f00_def_cl','eye_face.f00_egao_op','mouth.f00_a_op','mouth.f00_i_op','mouth.f00_u_op','mouth.f00_e_op','mouth.f00_o_op','mayuge.mayu00_oko_op','mayuge.mayu00_koma_op','mayuge.mayu00_odoro_op'];selected=set()
 for channel in channels:selected.update(resolve(target_morph(channel,all_names),available,groups))
 for name in selected:
  for offset in available[name].offsets:
   if np.linalg.norm(offset.offset)>1e-7:active[offset.index]=True
 rows=[];start=0
 for i,mat in enumerate(m.materials):
  count=mat.vertex_count//3;t=tri[start:start+count];start+=count;ids=np.unique(t);q=position[t];area=float(np.linalg.norm(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]),axis=1).sum()*.5);texture=m.textures[mat.texture].path if mat.texture>=0 else '';repair=error=None
  try:texture,repair=resolve_texture(texture,path.parent)
  except ValueError as e:error=str(e)
  rows.append(dict(id=str(i),name=mat.name,vertices=len(ids),head_fraction=float((head[ids]>.8).mean()) if len(ids) else 0.,eye_vertices=int((eye[ids]>.01).sum()),unmapped_vertices=int((unmapped[ids]>.01).sum()),facial_morph_vertices=int(active[ids].sum()),surface_area=area,opacity=float(mat.diffuse[3]),texture=texture,texture_resolution=repair,texture_error=error))
 result=decide_parts(rows,missing);result['errors']+= [dict(code='EYE_HIERARCHY',detail=x) for x in eye_issues]
 if missing:result['errors'].append(dict(code='MISSING_BONES',detail=missing))
 for key in ['cf_j_toes_L','cf_j_toes_R','cf_j_index01_L','cf_j_index01_R','cf_j_little01_L','cf_j_little01_R']:
  if key not in anchors:result['errors'].append(dict(code='BODY_MEASUREMENT_ANCHOR',detail=key))
 for name,channel in [('blink','eye_face.f00_def_cl'),('mouth','mouth.f00_a_op')]:
  expanded=resolve(target_morph(channel,all_names),available,groups)
  if not expanded:result['errors'].append(dict(code='MISSING_'+name.upper(),detail='No supported authored vertex/group expression'))
 result.update(source=str(path),source_sha256=fingerprint(path),vertices=len(position),materials=rows,eye_roots={['L','R'][i]:n for i,n in roots.items()},source_comments=m.comment,unsupported_morph_types=sorted({x.type_index() for x in m.morphs}-{0,1}),stage='preflight_only',requires_runtime_and_human_acceptance=True)
 return result

def inventory(root,mmd,output):
 spec=importlib.util.spec_from_file_location('pmx2kk_inventory_reader',str(Path(mmd)/'core/pmx/__init__.py'));reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader);logging.disable(logging.WARNING);cases=[]
 for path in sorted(Path(root).rglob('*.pmx')):
  try:result=inspect_model(path,reader)
  except Exception as e:result=dict(source=str(path),errors=[dict(code='READ_ERROR',detail=str(e))],stage='preflight_only')
  cases.append(result);print(path.name,'preflight blockers',len(result['errors']),flush=True)
 write_json(output,dict(schema=1,root=str(root),count=len(cases),preflight_without_blockers=sum(not x['errors'] for x in cases),cases=cases,not_runtime_acceptance=True));return cases
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('root');parser.add_argument('--mmd',required=True);parser.add_argument('--output',required=True);args=parser.parse_args();inventory(args.root,args.mmd,args.output)
