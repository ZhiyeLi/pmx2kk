"""Evidence-based part routing and explicit preflight, shared by UI and batch."""
if __package__:
 from .core import classify_material,map_bones
 from .source_semantics import eye_mapping
else:
 from core import classify_material,map_bones
 from source_semantics import eye_mapping

def decide_parts(rows,missing_bones=()):
 decisions=[];warnings=[];errors=[]
 for row in rows:
  repair=row.get('skin_weight_repair',{})
  if repair.get('vertices'):
   warnings.append(dict(code='CONTROL_WEIGHT_REPAIRED',part=row['id'],vertices=repair['vertices'],
    detail=row['name']+'：已在导出副本清理 '+str(repair['vertices'])+' 个顶点的少量全局控制骨权重（单点最多 '+format(repair['max_removed_fraction']*100,'.3f')+'%），并归一化原有变形骨权重；请检查局部衣物动作。'))
  old,confidence=classify_material(row['name'],row['head_fraction']);role=old;reason='generic material semantics'
  count=row['vertices'];head=row['head_fraction'];unknown=row.get('unmapped_vertices',0);active=row.get('facial_morph_vertices',0);eyes=row.get('eye_vertices',0)
  if row.get('opacity',1)<=1e-6:
   role='IGNORE';reason='source material is invisible at neutral opacity';warnings.append(dict(code='HIDDEN_MATERIAL',part=row['id'],detail='默认不可见材质不生成；材质表情未移植，若需要其特效须人工适配'))
  elif count and unknown==count and not missing_bones:
   role='IGNORE';reason='all vertices belong to unmapped independent control hierarchy';warnings.append(dict(code='DETACHED_PROP',part=row['id'],detail='独立控制道具未接入人物骨架，已排除；需要保留时另行映射'))
  elif unknown:
   errors.append(dict(code='PARTIAL_UNMAPPED_SKIN',part=row['id'],detail=str(unknown)+' 个顶点包含未映射骨骼；不能自动删除部分衣装'))
  elif role in ['FACE','FACE_DETAIL','IRIS','HEAD_ACCESSORY','HAIR'] and head<.5:
   role='BODY';reason='actual skin weights belong to the body, not the head'
  elif role in ['HEAD_ACCESSORY','HAIR'] and head<.95 and not active:
   role='BODY';reason='mixed head/body skin retained by full body rig; no height cut'
  elif eyes>0 and head>.7 and role not in ['FACE','HAIR']:
   role='IRIS' if eyes/max(1,count)>.5 else 'FACE_DETAIL';reason='measured eye-hierarchy skin weights'
  elif active and head>.7 and role not in ['FACE','IRIS','HAIR']:
   role='FACE_DETAIL';reason='nonzero authored facial morphs on head-weighted geometry'
  row.update(role=role,confidence=confidence,classification_reason=reason)
  decisions.append(dict(id=row['id'],name=row['name'],suggested=role,reason=reason))
 faces=[r for r in rows if r['role']=='FACE']
 if len(faces)>1:
  candidates=sorted(faces,key=lambda r:r.get('surface_area',0),reverse=True)
  if candidates[0].get('surface_area',0)>max(1e-12,candidates[1].get('surface_area',0))*1.5:
   primary=candidates[0]['id']
   for row in candidates[1:]:row['role']='FACE_DETAIL';row['classification_reason']='secondary facial layer; primary selected by measured surface area'
   for d in decisions:
    row=next(r for r in rows if r['id']==d['id']);d.update(suggested=row['role'],reason=row['classification_reason'])
  else:errors.append(dict(code='AMBIGUOUS_FACE',detail='多个脸部材质面积接近；需要人工选择皮肤层'))
 if not any(r['role']=='FACE' for r in rows):errors.append(dict(code='MISSING_FACE',detail='没有可靠的皮肤材质分类'))
 if not any(r['role']=='IRIS' for r in rows):errors.append(dict(code='MISSING_IRIS',detail='没有独立或明确的眼部材质；混合脸/眼网格需要人工分件'))
 for row in rows:
  if row['role']!='IGNORE' and row.get('texture_error'):errors.append(dict(code='TEXTURE',part=row['id'],detail=row['texture_error']))
 return dict(decisions=decisions,warnings=warnings,errors=errors)

def validate_report(report,recipe):
 """Never treat a user's old character-specific recipe as an automatic result."""
 roles=recipe['materials'];errors=[];manual=[]
 if report.get('missing_bones'):errors.append(dict(code='MISSING_BONES',detail=report['missing_bones']))
 roots,groups,issues=eye_mapping(report['bones'])
 if recipe['settings'].get('face_mode')=='SOURCE':
  errors.extend(dict(code='EYE_HIERARCHY',detail=x) for x in issues)
  if sum(v=='FACE' for v in roles.values())!=1:errors.append(dict(code='FACE_COUNT',detail='需要一个主要皮肤材质'))
  if not any(v=='IRIS' for v in roles.values()):errors.append(dict(code='IRIS_COUNT',detail='需要明确的眼部材质'))
 for row in report['materials']:
  role=roles.get(row['id'],row['role'])
  if role!=row['role']:manual.append(dict(part=row['id'],suggested=row['role'],chosen=role))
  if role=='IGNORE':continue
  if row.get('texture_error'):errors.append(dict(code='TEXTURE',part=row['id'],detail=row['texture_error']))
  if row.get('unmapped_vertices',0):
   bones=sorted(row.get('unresolved_bones',{}))
   detail=row['name']+'（材质 '+str(row['id'])+'）：'+str(row['unmapped_vertices'])+' 个顶点的未映射骨骼权重超过 1%'
   if bones:detail+='；骨骼：'+', '.join(bones)
   if 'max_unmapped_weight' in row:detail+='；单点最高 '+format(row['max_unmapped_weight']*100,'.3f')+'%'
   errors.append(dict(code='UNMAPPED_SKIN',part=row['id'],vertices=row['unmapped_vertices'],bones=bones,detail=detail))
 return dict(errors=errors,manual_material_overrides=manual,eye_roots={['L','R'][s]:n for s,n in roots.items()},eye_influences=len(groups),human_review=['部件分类与默认隐藏/独立道具处理','正侧斜脸型、开闭眼与视线','头颈接缝、手脚、衣装和动作','源模型许可与发布范围'])
