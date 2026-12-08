"""Incremental humanoid binding, independent of Blender and character identity.

Design follows VRM's required-first assignments, normalized name candidates and
ancestry filtering. KK keeps MMD's independent upper/lower torso branches.
"""
import re
import unicodedata
if __package__:
    from .core import map_bones, ALIASES, canonical
    from .source_semantics import eye_mapping
else:
    from core import map_bones, ALIASES, canonical
    from source_semantics import eye_mapping


SPECS={}
def spec(target,label,parent=None,required=False):
    SPECS[target]=dict(label=label,parent=parent,required=required)

for target,label,parent,required in [
    ('cf_j_hips','总腰 / Hips',None,False),('cf_j_waist01','骨盆 / 下半身',None,True),
    ('cf_j_spine01','下胸 / 上半身',None,True),('cf_j_spine02','中胸','cf_j_spine01',False),
    ('cf_j_spine03','胸部 / 上半身 2','cf_j_spine01',True),
    ('cf_j_neck','脖子','cf_j_spine01',True),('cf_j_head','头部','cf_j_neck',True),
    ('eye_L','左眼','cf_j_head',True),('eye_R','右眼','cf_j_head',True)]:spec(target,label,parent,required)
# These are SOURCE ancestry constraints, not the KK output skeleton. In MMD,
# shoulders may descend from upper-body 2 while arms branch from upper-body 1
# (e.g. a shoulder-cancel rig). Requiring chest -> shoulder -> arm would reject
# valid names and also make the same manual assignment impossible to confirm.
# The neck can likewise descend from a parallel torso deform chain rather than
# the named chest control. Keep the head/eye order strict; reject limb branches.
for side,label in [('L','左'),('R','右')]:
    for part,title,parent,required in [('shoulder','肩','cf_j_spine01',False),('arm00','上臂','cf_j_spine01',True),
        ('forearm01','前臂','cf_j_arm00_'+side,True),('hand','手腕','cf_j_forearm01_'+side,True),
        ('thigh00','大腿',None,True),('leg01','膝盖','cf_j_thigh00_'+side,True),
        ('foot','脚踝','cf_j_leg01_'+side,True),('toes','脚趾','cf_j_foot_'+side,True)]:
        spec('cf_j_'+part+'_'+side,label+title,parent,required)
    for finger,title in [('thumb','拇指'),('index','食指'),('middle','中指'),('ring','无名指'),('little','小指')]:
        for i in range(1,4):
            target=f'cf_j_{finger}0{i}_{side}'
            spec(target,label+title+str(i),'cf_j_hand_'+side if i==1 else f'cf_j_{finger}0{i-1}_{side}',i==1 and finger in ('index','little'))


def normalized(name):
    """Tokenize namespaces, CamelCase, side markers and numeric components."""
    name=unicodedata.normalize('NFKC',name).rsplit(':',1)[-1]
    name=re.sub(r'([a-z])([A-Z])',r'\1 \2',name)
    name=re.sub(r'(\d+)',r' \1 ',name).lower()
    tokens=[t for t in re.split(r'[\s_.\-(){}\[\]<>]+',name) if t]
    if tokens and tokens[0] in ('def','org','bip','bip01','mixamorig'):tokens.pop(0)
    # A Biped namespace commonly splits to "bip 01".
    if tokens and tokens[0].isdigit() and name.startswith('bip'):tokens.pop(0)
    tokens=[{'l':'left','r':'right','左':'left','右':'right'}.get(t,str(int(t)) if t.isdigit() else t) for t in tokens]
    sides=[t for t in tokens if t in ('left','right')]
    return ''.join(sides+[t for t in tokens if t not in ('left','right')])


NORMAL_NAMES={}
def aliases(target,*names):
    for name in names:NORMAL_NAMES[normalized(name)]=target
aliases('cf_j_waist01','pelvis','hip','hips')
aliases('cf_j_spine01','spine','waist')
aliases('cf_j_spine02','spine1','spine01')
aliases('cf_j_spine03','chest','upperchest','spine2','spine03')
aliases('cf_j_neck','neck','neck01');aliases('cf_j_head','head')
for side in ('left','right'):
    letter=side[0].upper()
    aliases('eye_'+letter,side+'eye','eye.'+letter)
    for part,names in [('shoulder',('shoulder','clavicle')),('arm00',('arm','upperarm','upper_arm')),
        ('forearm01',('forearm','lowerarm','elbow')),('hand',('hand','wrist')),('thigh00',('thigh','upperleg')),
        ('leg01',('calf','lowerleg','knee','shin')),('foot',('foot','ankle')),('toes',('toe','toes','toebase'))]:
        for name in names:aliases('cf_j_'+part+'_'+letter,side+name,name+'.'+letter)
    for finger in ('thumb','index','middle','ring','little','pinky'):
        dest='little' if finger=='pinky' else finger
        for i in range(1,4):aliases(f'cf_j_{dest}0{i}_{letter}',side+finger+str(i),side+'hand'+finger+str(i))


def helper(name):
    name=re.sub(r'([a-z])([A-Z])',r'\1 \2',name).lower()
    words=set(filter(None,re.split(r'[\s_.:\-]+',name)))
    return bool(words & {'ik','ctrl','control','controller','handle','dummy','shadow','target','pole','twist','roll','offset','end','helper','limit','lim'})


def ancestry(bones):
    by={b['name']:b for b in bones}
    # MMD D deform chains mirror the control leg chain. Anatomical toe tips
    # can belong to the control ankle while skinning uses its D counterpart.
    # Recognize only the named pair, not arbitrary bones sharing a target.
    mirrors={}
    for b in bones:
        key=canonical(b.get('original') or b['name'])
        base=re.sub(r'd(?=\.[lr]$|$)','',key)
        if ALIASES.get(key,'').startswith(('cf_j_thigh00_','cf_j_leg01_','cf_j_foot_')):
            mirrors.setdefault(base,set()).add(b['name'])
    paired={n:group for group in mirrors.values() for n in group}
    def is_parent(parent,child):
        seen=set();node=by.get(child,{}).get('parent')
        while node in by and node not in seen:
            if node==parent or node in paired.get(parent,set()):return True
            seen.add(node);node=by[node].get('parent')
        return False
    return by,is_parent


def related_targets(parent,child):
    seen=set();node=SPECS[child]['parent']
    while node in SPECS and node not in seen:
        if node==parent:return True
        seen.add(node);node=SPECS[node]['parent']
    return False


def neck_branch_valid(name,assigned,is_parent):
    chest=assigned.get('cf_j_spine03')
    if chest and is_parent(name,chest):return False
    for target in ('cf_j_shoulder_L','cf_j_shoulder_R','cf_j_arm00_L','cf_j_arm00_R',
                   'cf_j_thigh00_L','cf_j_thigh00_R'):
        limb=assigned.get(target)
        if limb and (is_parent(limb,name) or is_parent(name,limb)):return False
    return True


def candidates(target,bones,assigned,*,include_helpers=False):
    by,is_parent=ancestry(bones);used={n for t,n in assigned.items() if t!=target and n in by}
    parent=SPECS[target]['parent']
    while parent and not assigned.get(parent):parent=SPECS[parent]['parent']
    before=assigned.get(parent) if parent else None
    after=[n for t,n in assigned.items() if n in by and related_targets(target,t)]
    # Optional subdivisions refine the candidate interval without making them
    # mandatory or assuming MMD's pelvis is the parent of its upper torso.
    if target=='cf_j_spine03' and assigned.get('cf_j_spine02'):before=assigned['cf_j_spine02']
    allowed=[n for n in by if n not in used and (include_helpers or not helper(n))
        and (not before or before in by and is_parent(before,n))
        and all(is_parent(n,a) for a in after)]
    if target=='cf_j_neck':allowed=[n for n in allowed if neck_branch_valid(n,assigned,is_parent)]
    # A parallel shoulder branch is valid; a shoulder BELOW its arm is not.
    if target.startswith('cf_j_arm00_'):
        shoulder=assigned.get('cf_j_shoulder_'+target[-1])
        if shoulder in by:allowed=[n for n in allowed if not is_parent(n,shoulder)]
    if target.startswith('cf_j_shoulder_'):
        arm=assigned.get('cf_j_arm00_'+target[-1])
        if arm in by:allowed=[n for n in allowed if not is_parent(arm,n)]
    return allowed


def name_scores(bones,legacy=None):
    mapping,anchors,_=map_bones(bones,legacy)
    scores={t:{} for t in SPECS}
    for bone in bones:
        n=bone['name']
        if helper(n):continue
        target=mapping.get(n)
        if target in scores:
            score=300 if canonical(n) in ALIASES or canonical(bone.get('original','')) in ALIASES else 200
            if anchors.get(target)==n and canonical(n) in ALIASES:score+=5
            if ('D.' in n or n.endswith('D')) and anchors.get(target)==n:score+=20
            scores[target][n]=score
        for field,score in [('name',180),('original',170),('english',100)]:
            target=NORMAL_NAMES.get(normalized(bone.get(field,'')))
            if target in scores:scores[target][n]=max(score,scores[target].get(n,0))
    roots,_,_=eye_mapping(bones)
    for side,name in roots.items():scores['eye_'+('L' if side==0 else 'R')][name]=400
    return scores


def validate(bones,assigned):
    by,is_parent=ancestry(bones);errors={}
    def error(t,message):errors.setdefault(t,[]).append(message)
    for target,info in SPECS.items():
        name=assigned.get(target,'')
        if not name:
            if info['required']:error(target,'尚未绑定')
            continue
        if name not in by:error(target,'所选骨骼已删除或改名');continue
        duplicates=[t for t,n in assigned.items() if t!=target and n==name]
        if duplicates:error(target,'与 '+ '、'.join(SPECS[t]['label'] for t in duplicates if t in SPECS)+' 使用了同一骨骼')
        parent=info['parent']
        while parent and not assigned.get(parent):parent=SPECS[parent]['parent']
        if parent and assigned.get(parent) in by and not is_parent(assigned[parent],name):
            error(target,'应位于“'+SPECS[parent]['label']+'”的子层级')
    for side in ('L','R'):
        shoulder='cf_j_shoulder_'+side;arm='cf_j_arm00_'+side
        if assigned.get(shoulder) in by and assigned.get(arm) in by and is_parent(assigned[arm],assigned[shoulder]):error(shoulder,'肩骨不能位于上臂的子层级；允许肩骨与上臂在上身中分支')
    mid=assigned.get('cf_j_spine02');upper=assigned.get('cf_j_spine03')
    if mid in by and upper in by and not is_parent(mid,upper):error('cf_j_spine02','中胸应位于胸部之前')
    neck=assigned.get('cf_j_neck')
    if neck in by and not neck_branch_valid(neck,assigned,is_parent):error('cf_j_neck','脖子不能与四肢形成上下级，也不能位于胸部之前；允许上身中的平行分支')
    return errors


def solve(bones,assigned=None,legacy=None):
    """Only fill empty slots. Invalid or manual choices remain visible to fix."""
    assigned={k:v for k,v in (assigned or {}).items() if k in SPECS and v}
    scores=name_scores(bones,legacy);added={}
    order=sorted(SPECS,key=lambda t:not SPECS[t]['required'])
    for _ in range(len(SPECS)):
        changed=False
        for target in order:
            if assigned.get(target):continue
            allowed=candidates(target,bones,assigned)
            ranked=sorted(((scores[target][n],n) for n in allowed if n in scores[target]),reverse=True)
            chosen=None
            if ranked and (len(ranked)==1 or ranked[0][0]>ranked[1][0]):chosen=ranked[0][1]
            elif len(allowed)==1 and SPECS[target]['required']:
                # Structure-only inference must be bounded on BOTH sides.
                parent=SPECS[target]['parent']
                if parent and assigned.get(parent) and any(related_targets(target,t) for t in assigned):chosen=allowed[0]
            if chosen:assigned[target]=chosen;added[target]=chosen;changed=True
        if not changed:break
    errors=validate(bones,assigned)
    choices={t:candidates(t,bones,assigned) for t in SPECS}
    return dict(bindings=assigned,added=added,errors=errors,candidates=choices,complete=not errors)


class BindingRequired(ValueError):
    def __init__(self,issues):
        self.issues=issues
        super().__init__('骨骼绑定需要修正；请处理标红项后点击继续')


def preflight_issues(report,automation):
    """Structured recovery requests; unrelated texture/morph failures stay errors."""
    codes={'MISSING_BONES','EYE_HIERARCHY','UNMAPPED_SKIN','PARTIAL_UNMAPPED_SKIN'}
    errors=automation.get('errors',[])
    # Iris classification can fail as a consequence of unresolved eye roots.
    if any(e.get('code')=='EYE_HIERARCHY' for e in errors):codes.add('IRIS_COUNT')
    if not errors or any(e.get('code') not in codes for e in errors):return []
    result=[]
    for item in errors:
        if item['code']=='MISSING_BONES':
            result.extend(dict(target=t,message='导出预检仍缺少该骨骼') for t in item['detail'])
        elif item['code']=='EYE_HIERARCHY':
            target='eye_L' if str(item['detail']).startswith('eye_L') else 'eye_R'
            result.append(dict(target=target,message=item['detail']))
        elif item['code'] in ('UNMAPPED_SKIN','PARTIAL_UNMAPPED_SKIN'):
            result.extend(dict(source=n,message='此骨骼影响了未绑定的网格顶点') for n in item.get('bones',[]) if n!='无骨骼权重')
    return result
