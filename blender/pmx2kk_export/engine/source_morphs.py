"""Read PMX group expressions without dropping their vertex-morph dependencies."""
from pathlib import Path
import importlib.util,unicodedata,re

def canonical(name):return unicodedata.normalize('NFKC',name).strip()


def semantic_groups(available,groups):
 """Compose structured game expressions across sides and material layers.

 The numeric ordinal and material suffix are source bookkeeping, not a
 character identifier. Preserve authored aliases and explicit user bindings.
 Never infer expressions from an arbitrary substring (e.g. an eye-hide key).
 """
 result=dict(groups);keys=set(available);records=[]
 for name in sorted(keys):
  match=re.fullmatch(r'(EyeBrow|Eye|Mouth)_\d+_(L|R|0)\(([^()]+)\)(?:\[[^\[\]]+\])?',canonical(name),re.IGNORECASE)
  if match:
   family,side,expression=match.groups()
   records.append((name,family.lower(),side.upper(),expression.lower()))
 existing={canonical(n) for n in keys|set(groups)}
 def add(alias,family,expressions,sides):
  if canonical(alias) in existing:return
  for expression in expressions:
   matches=[(name,side) for name,kind,side,token in records if kind==family and token==expression.lower() and side in sides]
   if {side for _,side in matches}==set(sides):
    result[alias]=[(name,1.) for name,_ in matches];return
 add('blink','eye',('CloseA',),'LR')
 add('ウィンク','eye',('CloseA',),'L')
 add('ウィンク右','eye',('CloseA',),'R')
 for alias,vowel in zip(('あ','い','う','え','お'),'AIUEO'):
  add(alias,'mouth',(f'TalkA_{vowel}_L',f'TalkA_{vowel}_S'),'0')
 for alias,token in [('angry','IkariA'),('troubled','KomariA'),('surprised','OdorokiA')]:
  add(alias,'eyebrow',(token,),'LR')
 return result

def load_groups(source,reader_path):
 if Path(source).suffix.lower()=='.json':
  from scene_input import source as read_source
  data=read_source(source);groups=dict(data['groups'])
  # Explicit KK channel bindings override automatic aliases without altering the solver.
  groups.update(data.get('expressions',{}))
  return groups
 spec=importlib.util.spec_from_file_location('pmx2kk_source_pmx_reader',str(reader_path));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);model=module.load(str(source));groups={}
 for morph in model.morphs:
  if morph.type_index()==0:groups[morph.name]=[(model.morphs[o.morph].name,float(o.factor)) for o in morph.offsets]
 return semantic_groups((morph.name for morph in model.morphs),groups)

def resolve(name,available,groups,stack=()):
 if name is None:return {}
 aliases={canonical(k):k for k in list(available)+list(groups)};name=aliases.get(canonical(name),name)
 if name in stack:raise ValueError('Cyclic PMX group morph: '+str(stack+(name,)))
 if name in groups:
  result={}
  for child,factor in groups[name]:
   for key,value in resolve(child,available,groups,stack+(name,)).items():result[key]=result.get(key,0.)+factor*value
  return result
 return {name:1.} if name in available else {}


def select(keys,*candidates):
 aliases={canonical(k):k for k in keys};return next((aliases[canonical(k)] for k in candidates if canonical(k) in aliases),None)

def target_morph(name,available):
 if name in available:return name
 token=name.split('.')[-1][4:]
 if name.startswith('mayuge.'):
  token=name.split('.')[-1][7:];kind=token.rsplit('_',1)[0]
  choices={'def':(), 'oko':('怒り','真面目','angry'), 'koma':('困る','troubled'), 'tmara':('下','悲し'), 'gimoL':('上',), 'gimoR':('上',), 'sianL':('困る',), 'sianR':('困る',), 'oko2L':('怒り','真面目'), 'oko2R':('怒り','真面目'), 'sinken':('真面目',), 'huan':('困る','悲し'), 'odoro':('上','surprised'), 'rakutan':('悲し','下'), 'doya':('上',), 'winkl':(), 'winkr':()}
  return select(available,*choices.get(kind,()))
 if name.startswith('eye_face'):
  choices={
   'def_cl':('まばたき','瞬き','blink','e_close','Fcl_EYE_Close'),
   'gyu_cl':('笑い','笑い目','まばたき'), 'gyu02_cl':('まばたき','瞬き','blink'),
   'egao_cl':('笑い','笑い目','まばたき'),
   'winkl_op':('ウィンク','ウィンク左','e_smile_l','ウィンク2'),
   'winkr_op':('ウィンク右','右ウィンク','e_smile_r','ｳｨﾝｸ2右'),
   'gyul_op':('ウィンク2','ウィンク','e_close_l'),
   'gyur_op':('ｳｨﾝｸ2右','右ウィンク2','ウィンク右','e_close_r'),
   'gyul02_op':('ウィンク3','ウィンク2','ウィンク'),
   'gyur02_op':('右ウィンク3','ｳｨﾝｸ2右','ウィンク右'),
   'setunai_op':('じと目','ジト目','悲しむ','Fcl_EYE_Sorrow'),
   'tere_op':('なごみ','目を細める','Fcl_EYE_Fun'),
   'ikari_op':('怒り目','ｷﾘｯ','敵意','e_angry','Fcl_EYE_Angry'),
   'sinken_op':('ｷﾘｯ','怒り目','Eye_Hostility'),
   'tumara_op':('じと目','ジト目','Eye_Tired'),
   'kurusi_op':('はぅ','なごみ','じと目'),
   'keno_op':('じと目','ジト目','Eye_Hostility'),
   'sian_op':('じと目','なごみ'),
   'kanasi_op':('悲しむ','じと目','Fcl_EYE_Sorrow'),
   'naki_op':('悲しむ','Eye_Wail','笑い'),
   'aseri_op':('びっくり','e_surprise','Fcl_EYE_Surprised','はちゅ目'),
   'rakutan_op':('じと目','Eye_Tired','なごみ'),
   'komaru_op':('なごみ','じと目'),
   'doya_op':('ｷﾘｯ','目を細める','じと目'),
   'egao_op':('笑い','笑い目','e_smile'),
   'bisyou_op':('目を細める','なごみ','笑い')}
  return select(available,*choices.get(token,()))
 if token=='def_cl':return None
 # Tongue channels must never silently become the generic A mouth.
 if token in ['pero_cl','name_op','name02_op']:
  choices={'pero_cl':('てへぺろ','ぺろっ','ぺろり','べー','tongueOut','Fcl_MTH_tongueOut_Group'),
           'name_op':('べー','ぺろっ','てへぺろ','tongueOut','Fcl_MTH_tongueOut_Group'),
           'name02_op':('ぺろり','てへぺろ2','ぺろっ','Fcl_MTH_tongueUp_Group','べー')}
  return select(available,*choices[token])
 vowel=next((v for v in 'aiueo' if token.startswith(v+'_')),None)
 if vowel:return select(available,dict(a='あ',i='い',u='う',e='え',o='お')[vowel], 'm_normal_'+vowel,'Fcl_MTH_'+vowel.upper()+'_Group')
 if token.startswith('n_'):return select(available,'ん','一文字','m_normal_n','Fcl_MTH_Neutral')
 if 'neko' in token:return select(available,'ω□' if token.endswith('_op') else 'ω','ω','ねこ口')
 choices={
  'def_op':('あ','あ2','m_normal_a'), 'egao_op':('ワ','あ2','m_smile_a','あ'),
  'bisyou_op':('にやり','にやり2','にっこり','m_smile_n'),
  'uresi_cl':('にっこり','口角上げ','にやり','m_smile_n'),
  'uresi_op':('ワ','m_smile_a','あ2','あ'), 'uresi_s_op':('m_smile_e','ワ','あ2','あ'), 'uresi_ss_op':('m_smile_i','にっこり','ワ','あ'),
  'doki_cl':('一文字','ん'), 'doki_s_op':('お','う'), 'doki_s_cl':('ん','一文字'), 'doki_ss_cl':('ん',), 'doki_ss_op':('お','う'),
  'ikari_cl':('口角下げ','∧','m_angry_n'), 'ikari_op':('□','m_angry_a','え','い'), 'ikari02_op':('□1','m_angry_i','歯見せ','食いしばり','いー','い2','い1','い','え'),
  'sinken02_op':('m_angry_e','え2','い1','いー','い','え'), 'sinken03_cl':('∧','口角下げ','m_angry_n'), 'sinken03_op':('m_angry_a','え','あ'),
  'keno_op':('∧','口角下げ','い'), 'sabisi_op':('▲','∧','口角下げ'),
  'aseri_op':('□','▲','え','あ'), 'human_cl':('∧','口角下げ'),
  'akire_op':('お','あ2','あ'), 'odoro_op':('わー','□','お','あ'), 'odoro_s_op':('お','う'),
  'doya_cl':('にやり2','にやり','口角上げ'), 'doya_op':('にっこり','にやり2','ワ'),
  'kuwae_op':('う','お'), 'kisu_op':('口すぼめ','うー','う'),
  'san_op':('ω','ねこ口'), 'niko_cl':('にっこり','にやり','口角上げ'), 'niko_op':('にっこり','ワ','m_smile_a','あ'),
  'mogu_op':('ω□','う','お'), 'mogu_cl':('ω','ん'), 'tabe_op':('あ2','あ','お')}
 return select(available,*choices.get(token,()))


def morph_plan(name,available,groups):
 selected=target_morph(name,set(available)|set(groups));expanded=resolve(selected,available,groups)
 token=name.split('.')[-1][4:];factor=1.
 # Native small/very-small endpoints share source semantics, not full amplitude.
 if '_ss_' in token:factor=.3
 elif '_s_' in token:factor=.55
 return {k:v*factor for k,v in expanded.items()},dict(source=selected,status='authored' if expanded and factor==1 else 'scaled authored' if expanded else 'unsupported or neutral',amplitude=factor)

