"""Keep authored skin lighting consistent across source head/outfit partitions."""
import re
import UnityPy
from .modern_assets import save


def source_skin_ids(report):
    # Source material semantics, never character identity or material indices.
    pattern=r'肌|皮肤|皮膚|skin|^(?:body|体|身体|素体)$'
    return {str(r['id']) for r in report['materials']
            if r['role']=='BODY' and re.search(pattern,r['name'],re.I)}


def synchronize(face_raw,outfit_raw,skin_ids,face_slot=1):
    head=UnityPy.load(face_raw);outfit=UnityPy.load(outfit_raw)
    renderer=next(o.read() for o in head.objects if o.type.name=='SkinnedMeshRenderer'
                  and o.read().m_Mesh.read().m_Name.startswith('PM51_face'))
    reference=renderer.m_Materials[face_slot].read_typetree()
    values=dict(reference['m_SavedProperties']['m_Floats'])
    # Texture, tint, UV, normals and geometry are deliberately left authored.
    # The source diffuse shader inherited cloth-specific defaults here, even
    # when a recovered neck patch was copied into the head prefab.
    properties=('_SpecularPower','_ambientshadowOFF')
    changed=[]
    for env,is_head in ((head,True),(outfit,False)):
        for obj in env.objects:
            if obj.type.name!='Material':continue
            tree=obj.read_typetree();name=tree['m_Name']
            selected=name.startswith('PMX2KK_face_restored_') if is_head else name in {'pmx2kk_mat_'+i for i in skin_ids}
            if not selected:continue
            props=tree['m_SavedProperties']['m_Floats'];updates=[]
            for i,(key,value) in enumerate(props):
                if key in properties and key in values and value!=values[key]:
                    updates.append(dict(property=key,before=value,after=values[key]));props[i]=(key,values[key])
            if updates:save(obj,tree);changed.append(dict(material=name,changes=updates))
    return head.file.save(),outfit.file.save(),dict(materials=changed,source_texture_unchanged=True,source_geometry_unchanged=True)
