"""Generic source skeleton semantics; no model names, IDs or measurements."""
import re,unicodedata

def eye_side(name):
 n=unicodedata.normalize('NFKC',name).strip().lower()
 flat=re.sub(r'[\s_.-]+','',n)
 for side,jp,en in [(0,'左','left'),(1,'右','right')]:
  letter='l' if side==0 else 'r'
  if flat in [jp+'目',jp+'眼','目'+letter,'eye'+letter,en+'eye','eye'+en]:return side
  if re.fullmatch(r'eye'+letter+r'\d+(?:\d+)*(?:jnt|joint)?',flat):return side
 return None

def eye_mapping(bones):
 byname={b['name']:b for b in bones};candidates={0:set(),1:set()}
 for b in bones:
  sides={s for name in [b['name'],b.get('original',''),b.get('english','')] if (s:=eye_side(name)) is not None}
  if len(sides)==1:candidates[sides.pop()].add(b['name'])
 def ancestor_in(name,group):
  seen=set();n=byname[name].get('parent')
  while n in byname and n not in seen:
   if n in group:return True
   seen.add(n);n=byname[n].get('parent')
  return False
 roots={};issues=[]
 for side,names in candidates.items():
  top=sorted(n for n in names if not ancestor_in(n,names))
  if len(top)!=1:issues.append('eye_'+['L','R'][side]+': expected one semantic root, found '+str(top))
  else:roots[side]=top[0]
 groups={}
 for b in bones:
  n=b['name'];seen=set()
  while n in byname and n not in seen:
   side=next((s for s,r in roots.items() if r==n),None)
   if side is not None:groups[b['name']]=side;break
   seen.add(n);n=byname[n].get('parent')
 return roots,groups,issues
