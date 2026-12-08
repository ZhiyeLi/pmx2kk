"""Blender-independent recipes, identity, classification and job utilities."""
import hashlib,json,re,os,subprocess,time,unicodedata
from pathlib import Path

VERSION='0.3.18'
TEMPLATE_VERSION='0.2.1'  # Extraction schema unchanged; reuse the native resource cache.
ROLES=('AUTO','BODY','HAIR','HEAD_ACCESSORY','FACE','IRIS','FACE_DETAIL','IGNORE','SPLIT_HOOD')

def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def write_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(path)

def fingerprint(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def identity(source):
    digest=fingerprint(source);key='p'+digest[:12]+'n310'
    # Unique bundle/CAB/GUID namespace. Local list IDs are in the Sideloader
    # namespace and remain stable when the same source is rebuilt.
    return dict(key=key,guid='local.pmx2kk.'+key,source_sha256=digest,
                ids={n:100000+int(digest[i:i+6],16) for n,i in [('hair',0),('outfit',6),('face',12),('iris_l',18),('iris_r',24)]})

def new_recipe(source,output,game,sb3,mmd='',shader='',base_card=''):
    source=Path(source).resolve();output=Path(output).resolve()
    if not source.is_file() or source.suffix.lower()!='.pmx':raise ValueError('请选择存在的 PMX 文件')
    if output==source.parent or output in source.parents:raise ValueError('输出目录不能是源模型目录或其上级；请选择单独的工作目录')
    return dict(schema=1,version=VERSION,source=str(source),output=str(output),game=str(Path(game).resolve()),
                sb3=str(Path(sb3).resolve()),mmd=str(mmd),shader_template=str(shader),base_card=str(base_card),
                name=source.stem,identity=identity(source),materials={},bone_overrides={},
                settings=dict(height_mode='SOURCE',face_skin_match=False,proportion_mode='AUTO',fit_environment='',face_mode='SOURCE',eye_refine=True,import_scale=.08,body_width=1.0,face_strength=1.0,hair_scale=1.0,
                hair_offset=[0,0,0],hood_cut=1.0,hair_physics='AUTO',damping=.55,stiffness=.85,
                elasticity=.35,inertia=.8,outline=0.0,simplify_large_meshes=False),confirmed=False)

def validate_recipe(r,building=False):
    if r.get('schema')!=1:raise ValueError('配置版本不支持')
    if fingerprint(r['source'])!=r['identity']['source_sha256']:raise ValueError('源 PMX 已改变，请重新检查并创建配置')
    if building:
        if r['settings'].get('hair_physics')=='AUTO' and r['settings'].get('face_mode')!='SOURCE':raise ValueError('AUTO 物理目前需要 SOURCE 头模；原生近似脸模式请明确选择 STATIC 或 FRINGE')
        if r['settings'].get('face_mode')=='SOURCE' and not (Path(r['game'])/'BepInEx/plugins/LitJSON.dll').is_file():raise ValueError('源模型运行库需要本机 LitJSON.dll（BepInEx/plugins）')
        if __package__:
            from .abmx import load_profile
        else:
            from abmx import load_profile
        if r['settings'].get('proportion_mode','PROFILE')!='AUTO':load_profile(r)
        else:
            if __package__:
                from .auto_fit import environment
            else:
                from auto_fit import environment
            environment(r)
        if r.get('version')!=VERSION or 'iris_l' not in r['identity']['ids']:
            raise ValueError('旧版配方需要重新“检查 PMX”，建立 '+VERSION+' 独立任务后再转换')
        if not r.get('confirmed'):raise ValueError('请先确认部件和骨骼映射')
        report_path=job_path(r)/'inspect.json'
        if report_path.exists():
            if __package__:from .preflight import validate_report
            else:from preflight import validate_report
            result=validate_report(read_json(report_path),r)
            if result['errors']:raise ValueError('自动预检未通过：'+json.dumps(result['errors'],ensure_ascii=False))
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'setup'))
        from game_profile import required_files
        required=required_files(Path(r['game']))
        for p in required:
            if not (Path(r['game'])/p).is_file():raise ValueError('缺少原版 KK 资源：'+p)
        for p in ['SB3Utility.dll','plugins/UnityPlugin.dll','plugins/SB3UtilityFBX.dll']:
            if not (Path(r['sb3'])/p).is_file():raise ValueError('SB3Utility 路径无效：'+p)
        if not Path(r['shader_template']).is_file():raise ValueError('请指定本地 Studio 材质模板 bundle')
        if r.get('base_card') and r['settings'].get('face_mode')!='SOURCE' and not list((Path(r['game'])/'BepInEx/plugins').rglob('KK_OverlayMods.dll')):
            raise ValueError('原色瞳孔人物卡需要 KK_OverlayMods（KSOX）；请在 KK 安装该插件后生成')

def job_path(r):return Path(r['output'])/r['identity']['key']

def status(job,phase,message,progress=0,**extra):
    write_json(Path(job)/'status.json',dict(phase=phase,message=message,progress=progress,time=time.time(),**extra))

def run(cmd,log,env=None):
    flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
    with open(log,'a',encoding='utf8') as f:
        process=subprocess.run([str(x) for x in cmd],stdout=f,stderr=subprocess.STDOUT,env=env,creationflags=flags)
    if process.returncode:raise RuntimeError('处理失败，详见日志：'+str(log))

def canonical(name):
    return unicodedata.normalize('NFKC',name).replace(' ', '').replace('_','').lower()

def bone_targets():
    aliases={}
    def put(target,*names):
        for n in names:aliases[canonical(n)]=target
    for src,dst,eng in [('腰','hips','hips'),('下半身','waist01','lowerbody'),('上半身','spine01','upperbody'),
        ('上半身2','spine03','upperbody2'),('首','neck','neck'),('頭','head','head')]:put('cf_j_'+dst,src,eng,'cf_j_'+dst)
    # English game/Blender rigs need not have MMD's Japanese bone names.
    # Keep exact semantic aliases: never match "Arm_L_Handle" as "Arm_L".
    put('cf_j_waist01','hip','pelvis')
    put('cf_j_spine01','waist','spine')
    put('cf_j_spine03','chest','upperchest')
    put('cf_j_spine02','cf_j_spine02')
    english_limbs={'shoulder':('shoulder','clavicle'), 'arm00':('arm','upperarm'),
        'forearm01':('elbow','forearm','lowerarm'), 'hand':('wrist','hand'),
        'thigh00':('thigh','upperleg','leg'), 'leg01':('knee','calf','shin','lowerleg'),
        'foot':('ankle','foot'), 'toes':('toe','toes')}
    for s,jp,en in [('L','左','left'),('R','右','right')]:
        for dst,names in english_limbs.items():
            for eng in names:
                put('cf_j_'+dst+'_'+s,eng+s,s+eng,eng+'.'+s,s+'.'+eng,en+eng,eng+en)
        for src,dst,eng in [('肩','shoulder','shoulder'),('腕','arm00','arm'),('ひじ','forearm01','elbow'),
            ('肘','forearm01','elbow'),('手首','hand','wrist'),('足','thigh00','leg'),('足D','thigh00','legd'),
            ('ひざ','leg01','knee'),('膝','leg01','knee'),('ひざD','leg01','kneed'),('足首','foot','ankle'),
            ('足首D','foot','ankled'),('足先EX','toes','toeex'),('つま先','toes','toe')]:
            put('cf_j_'+dst+'_'+s,src+'.'+s,jp+src,eng+'.'+s,en+eng,'cf_j_'+dst+'_'+s)
        for src,dst in [('親指','thumb'),('人指','index'),('人差指','index'),('中指','middle'),('薬指','ring'),('小指','little')]:
            for i in range(1,4):
                p=i-1 if dst=='thumb' else i
                put('cf_j_'+dst+'0'+str(i)+'_'+s,src+'０１２３'[p]+'.'+s,src+str(p)+'.'+s,
                    jp+src+'０１２３'[p],jp+src+str(p),en+dst+str(i),'cf_j_'+dst+'0'+str(i)+'_'+s)
                for eng in ((dst,'pinky') if dst=='little' else (dst,)):
                    for number in (str(i),format(i,'02d')):
                        put('cf_j_'+dst+'0'+str(i)+'_'+s,eng+number+s,eng+number+'.'+s,
                            s+eng+number,s+'.'+eng+number,en+eng+number,eng+number+en)
    return aliases

ALIASES=bone_targets()
REQUIRED=['cf_j_'+n for n in ['waist01','spine01','spine03','neck','head']]+[
    'cf_j_'+n+'_'+s for s in ['L','R'] for n in ['arm00','forearm01','hand','thigh00','leg01','foot']]

def map_bones(bones,overrides=None,*,deform_sources=None):
    result={};overrides=overrides or {}
    for b in bones:
        if b['name'] in overrides:
            if overrides[b['name']]:result[b['name']]=overrides[b['name']]
            continue
        for name in [b['name'],b.get('original',''),b.get('english','')]:
            if canonical(name) in ALIASES:result[b['name']]=ALIASES[canonical(name)];break
    _english_torso(bones,result,overrides)
    if __package__:from .deform_bones import limb_deform_sources
    else:from deform_bones import limb_deform_sources
    # Full-copy deform chains can run parallel to the named control hierarchy.
    # Ancestor fallback alone incorrectly binds their knees/ankles to the thigh.
    followers=limb_deform_sources(bones,result,overrides)
    for name,driver in followers.items():result[name]=result[driver]
    if deform_sources is not None:deform_sources.update(followers)
    # Prefer PMX deform D bones over control bones for fitting landmarks.
    anchors={}
    for name,target in result.items():
        if target not in anchors or 'D.' in name or name.endswith('D'):anchors[target]=name
    # Anatomical landmarks chosen in the binding dialog take precedence over
    # automatic deform/control aliases and auxiliary skin-follow overrides.
    for b in bones:
        target=b.get('binding_anchor')
        if target and target.startswith('cf_j_'):
            result[b['name']]=target;anchors[target]=b['name']
    return result,anchors,[n for n in REQUIRED if n not in anchors]


def _english_torso(bones,mapping,overrides):
    """Disambiguate English torso subdivisions by hierarchy, not character data."""
    by_name={b['name']:b for b in bones}
    def ancestor(a,b):
        seen=set();n=by_name[b].get('parent')
        while n in by_name and n not in seen:
            if n==a:return True
            seen.add(n);n=by_name[n].get('parent')
        return False
    def candidates(alias,target):
        return [b['name'] for b in bones if b['name'] not in overrides
            and mapping.get(b['name'])==target
            and any(canonical(b.get(k,''))==alias for k in ('name','original','english'))]
    # Some humanoid rigs call the only pelvis "Hips". MMD rigs may also have
    # a separate lower-body bone; preserve that existing mapping when present.
    if 'cf_j_waist01' not in mapping.values():
        legs=[n for n,t in mapping.items() if t in ('cf_j_thigh00_L','cf_j_thigh00_R')]
        hips=[n for n in candidates('hips','cf_j_hips') if legs and all(ancestor(n,leg) for leg in legs)]
        if len(hips)==1:mapping[hips[0]]='cf_j_waist01'
    # Hip -> Waist -> Spine -> Chest uses three spine joints. Without this
    # distinction two independent joints would collapse onto cf_j_spine01.
    waists=candidates('waist','cf_j_spine01');spines=candidates('spine','cf_j_spine01')
    chests=candidates('chest','cf_j_spine03')+candidates('upperchest','cf_j_spine03')
    for spine in spines:
        if any(ancestor(waist,spine) for waist in waists) and any(ancestor(spine,chest) for chest in chests):
            mapping[spine]='cf_j_spine02'

def classify_material(name,head_fraction):
    n=unicodedata.normalize('NFKC',name).lower().strip()
    if any(x in n for x in ['脸红','頬染','cheek','照れ','青ざめ','腹黒','涙','二重','齿','歯']):return 'FACE_DETAIL',.9
    if re.fullmatch(r'(面|頭|颜)[0-9]*',n):return 'FACE',.85
    if n in ['eye','eyes','瞳','瞳孔'] or any(x in n for x in ['眼睛','瞳孔','iris']):
        if not any(x in n for x in ['高光','highlight','白','white']):return 'IRIS',.9
    if any(x in n for x in ['发带','头带','头饰','耳环','耳飾','兜帽','halo','光环','角']):return 'HEAD_ACCESSORY',.75
    if any(x in n for x in ['髪','发','hair','まつ毛','前髮','後髮']) and '发光' not in n:
        return ('FACE_DETAIL' if any(x in n for x in ['まつ毛','睫','eyelash']) else 'HAIR',.95)
    if any(x in n for x in ['睫','眉','眼','目','瞳','歯','牙','舌','口内','口腔','eye','brow','teeth','mouth','表情','expression']):return 'FACE_DETAIL',.95
    if any(x in n for x in ['顔','脸','face']) or n=='head':return 'FACE',.95
    if any(x in n for x in ['帽','头饰','頭飾','halo','光环','角','耳饰']):return 'HEAD_ACCESSORY',.75
    if any(x in n for x in ['body','体','皮肤','肌','skin']):return 'BODY',.8
    if head_fraction>.85:return 'HEAD_ACCESSORY',.35
    return 'BODY',.55

