"""Check cleanup on captured material meshes without touching their files."""
import argparse
import copy
import json
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from skin_weights import repair,part_evidence
from preflight import validate_report

parser=argparse.ArgumentParser()
parser.add_argument('job',type=Path)
parser.add_argument('--expected-changes',type=int,required=True)
args=parser.parse_args()
read=lambda name:json.loads((args.job/name).read_text(encoding='utf-8-sig'))
report=read('inspect.json');source=read('source.json');recipe=read('recipe.json')
geometry=np.load(args.job/'scene-geometry.npz')
patched=copy.deepcopy(report);changed=0;parts=[]
for material in source['materials']:
    original=copy.deepcopy(material['weights'])
    rows,audit=repair(report['bones'],report['bone_mapping'],material['weights'],geometry['triangles_'+material['id']],recipe.get('bone_overrides'))
    assert original==material['weights']
    touched={c['vertex'] for c in audit['changes']}
    for i,(before,after) in enumerate(zip(original,rows)):
        if i in touched:assert abs(sum(w for _,w in after)-1)<1e-7
        else:assert before==after
    row=next(x for x in patched['materials'] if x['id']==material['id'])
    fixed=sum(sum(w for n,w in c['control_weights'])>.01 for c in audit['changes'])
    row['unmapped_vertices']-=fixed
    row['skin_weight_repair']=part_evidence(audit,range(len(rows)))
    changed+=len(touched)
    if touched:parts.append(dict(id=material['id'],name=material['name'],changed=len(touched),fixed_blocking_vertices=fixed))
assert changed==args.expected_changes,(changed,args.expected_changes)
errors=validate_report(patched,recipe)['errors']
assert not errors,errors
print(json.dumps(dict(changed=changed,parts=parts,preflight_errors=errors,unaffected_rows_identical=True),ensure_ascii=False,indent=2))
