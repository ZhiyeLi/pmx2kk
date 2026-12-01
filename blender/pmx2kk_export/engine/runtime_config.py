"""Embed all measured runtime inputs in the generated head asset bundle."""
from core import read_json,write_json

def prepare(job):
    seam=read_json(job/'body-seam.json');seam['bindposes']=[dict(values=row) for row in seam['bindposes']]
    profile=read_json(job/'auto-abmx.json');rig=read_json(profile['target_rig_snapshot'])
    from body_motion import runtime_fields
    seam.update(runtime_fields(profile))
    data=dict(schema=2,version='0.3.18',body=seam,physics=read_json(job/'source-physics.json'),headSamples=read_json(job/'source-head-color.json'),neutral=[dict(name=b['name'],values=b['matrix']) for b in rig['bones']])
    recipe=read_json(job/'recipe.json');head=read_json(job/'source-head-build.json')
    data['restModifiers']=[dict(name=m['bone'],scale=m.get('scale',[1.,1.,1.])) for m in profile['modifiers']]
    data['skinColor']=dict(enabled=bool(recipe['settings'].get('face_skin_match',False)),slots=[i+1 for i,x in enumerate(head['parts']) if x['role']=='FACE'])
    write_json(job/'runtime036.json',data)

