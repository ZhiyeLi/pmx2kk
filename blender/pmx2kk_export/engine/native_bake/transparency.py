"""Bake source alpha into native lit materials, without a player-side script."""
import copy
import json
from pathlib import Path

import UnityPy
from PIL import Image
from UnityPy.enums import TextureFormat
from .modern_assets import save, ptr


def shader_tree(tree, name):
    tree=copy.deepcopy(tree);parsed=tree['m_ParsedForm'];parsed['m_Name']=name
    for sub in parsed['m_SubShaders']:
        # Transparent cloth must not lay down a solid shadow or coverage mask.
        sub['m_Passes']=[p for p in sub['m_Passes'] if p['m_State']['m_Name']=='FORWARD']
        if not sub['m_Passes']:raise ValueError('原生透明材质缺少 FORWARD pass')
        for render_pass in sub['m_Passes']:
            state=render_pass['m_State']
            # Blended color cannot write depth: later skin/clothing draws must
            # remain visible through it. Final opaque coverage is drawn separately.
            state['zWrite'].update(val=0.,name='<noninit>')
            state['alphaToMask'].update(val=0.,name='<noninit>')
    return tree


def write(workspace, job, game):
    workspace=Path(workspace);job=Path(job)
    modes=json.loads((job/'texture-alpha.json').read_text(encoding='utf8'))
    blended={'pmx2kk_mat_'+r['material'] for r in modes if r.get('mode')=='BLEND'}
    proof=dict(materials=[],shader='Shader Forge/main_item_studio_alpha',runtime_required=False)
    if not blended:
        (workspace/'assets/transparency.json').write_text(json.dumps(proof,indent=2));return proof
    spec=json.loads((workspace/'assets/assets.json').read_text(encoding='utf8'))
    source=UnityPy.load(str(Path(game)/'abdata/studio/mat/00.unity3d'))
    shader=next((o for o in source.objects if o.type.name=='Shader' and o.read_typetree().get('m_ParsedForm',{}).get('m_Name')==proof['shader']),None)
    if shader is None:raise ValueError('游戏缺少原生透明混合材质，不能将半透明衣物降级成不透明；请检查游戏资源')
    found=set()
    for kind in ('hair','outfit'):
        path=Path(spec['bundle'])/(kind+'.unity3d')
        if not path.exists():continue
        env=UnityPy.load(str(path))
        materials=[o for o in env.objects if o.type.name=='Material' and o.read_typetree()['m_Name'] in blended]
        if not materials:continue
        cab=materials[0].assets_file
        def clone_shader():
            obj=copy.copy(shader);obj.path_id=max(cab.objects)+1;obj.data=None;obj.assets_file=cab
            typ=shader.serialized_type
            idx=next((i for i,t in enumerate(cab.types) if (t.class_id,t.script_id,t.old_type_hash)==(typ.class_id,typ.script_id,typ.old_type_hash)),None)
            if idx is None:idx=len(cab.types);cab.types.append(copy.copy(typ))
            obj.type_id=idx;obj.serialized_type=cab.types[idx];cab.objects[obj.path_id]=obj
            tree=shader_tree(shader.read_typetree(),'PMX2KK/SourceAlphaLit/'+spec['key']+'/'+kind)
            # Native shaders may retain default textures/dependencies in another CAB.
            def relocate(value):
                if isinstance(value,dict):
                    if set(value)=={'m_FileID','m_PathID'} and value['m_PathID']:
                        if not value['m_FileID']:raise ValueError('原生透明着色器有未支持的本地资源依赖')
                        ext=shader.assets_file.externals[value['m_FileID']-1]
                        i=next((i for i,e in enumerate(cab.externals) if e.path==ext.path),None)
                        if i is None:i=len(cab.externals);cab.externals.append(copy.copy(ext))
                        value['m_FileID']=i+1
                    else:
                        for v in value.values():relocate(v)
                elif isinstance(value,(list,tuple)):
                    for v in value:relocate(v)
            relocate(tree);save(obj,tree);return obj
        new_shader=clone_shader()
        for material in materials:
            tree=material.read_typetree();name=tree['m_Name'];found.add(name)
            texptr=dict(tree['m_SavedProperties']['m_TexEnvs'])['_MainTex']['m_Texture']
            if texptr['m_FileID'] or not texptr['m_PathID']:raise ValueError('半透明材质的原始贴图引用无效：'+name)
            texture=cab.objects[texptr['m_PathID']];tex=texture.read()
            # Read the export PNG, never a GPU readback or an alpha-lifted copy.
            with Image.open(job/'textures'/(name+'.png')) as image:tex.set_image(image.convert('RGBA'),target_format=TextureFormat.RGBA32)
            save(texture,tex)
            tree['m_Shader']=ptr(new_shader);tree['m_ShaderKeywords']='';tree['m_CustomRenderQueue']=3000
            values=dict(tree['m_SavedProperties']['m_Floats']);values.update(_alpha=1.,_Cutoff=1./255.,_rimV=0.,_EmissionPower=0.)
            tree['m_SavedProperties']['m_Floats']=list(values.items());save(material,tree)
            proof['materials'].append(dict(bundle=kind,material=name,texture=tex.m_Name,queue=3000,zwrite=False,shadow_caster=False))
        path.write_bytes(env.file.save())
    if found!=blended:raise ValueError('半透明材质在最终资源中丢失：'+', '.join(sorted(blended-found)))
    (workspace/'assets/transparency.json').write_text(json.dumps(proof,indent=2),encoding='utf8')
    return proof
