"""Render opaque texels before blended color without changing the source mesh."""
import copy
import json
from pathlib import Path
import zipfile
import numpy as np
import UnityPy
from PIL import Image
from UnityPy.enums import TextureFormat
from .modern_assets import save,ptr

PREFIX='PMX2KK/SourceAlphaLit/'
OPAQUE_PREFIX='PMX2KK/SourceOpaqueCoverage/'


def opaque_pixels(rgba):
    result=np.array(rgba,dtype=np.uint8,copy=True)
    result[...,3]=np.where(result[...,3]==255,255,0)
    return result


def blended_pixels(rgba):
    result=np.array(rgba,dtype=np.uint8,copy=True)
    result[...,3]=np.where(result[...,3]==255,0,result[...,3])
    return result


def append_draws(mesh,renderer,pairs):
    """Extra draw ranges reference existing indices; vertices/skin/shapes stay intact."""
    mesh=copy.deepcopy(mesh);renderer=copy.deepcopy(renderer)
    original=list(mesh['m_SubMeshes']);materials=list(renderer['m_Materials'])
    if len(original)!=len(materials):raise ValueError('透明网格的材质槽与子网格数量不一致')
    for slot,material in pairs:
        mesh['m_SubMeshes'].append(copy.deepcopy(original[slot]))
        renderer['m_Materials'].append(material)
    return mesh,renderer


def bundle(raw):
    env=UnityPy.load(raw);proof=[];changed=False
    # This runs after source-head recovery, when final triangle ranges are known.
    renderers=[o for o in env.objects if o.type.name=='SkinnedMeshRenderer']
    caches={}
    for renderer in renderers:
        cab=renderer.assets_file
        cache=caches.setdefault(id(cab),dict(shaders={},materials={},textures={},meshes={},added=[]))
        def clone(source,tree):
            obj=copy.copy(source);obj.path_id=max(cab.objects)+1;obj.data=None;obj.assets_file=cab
            cab.objects[obj.path_id]=obj;save(obj,tree);cache['added'].append(ptr(obj));return obj
        rt=renderer.read_typetree();mesh=renderer.read().m_Mesh.deref()
        if not mesh:continue
        mt=mesh.read_typetree();pairs=[]
        # Preserve original material slots for native clothing and skin bookkeeping.
        for slot,p in enumerate(list(rt['m_Materials'])):
            material=cab.objects.get(p['m_PathID']) if not p['m_FileID'] else None
            if material is None:continue
            tree=material.read_typetree();sp=tree['m_Shader']
            shader=cab.objects.get(sp['m_PathID']) if not sp['m_FileID'] else None
            if shader is None:continue
            st=shader.read_typetree();name=st.get('m_ParsedForm',{}).get('m_Name','')
            if name.startswith(OPAQUE_PREFIX):continue
            if not name.startswith(PREFIX):continue
            if any(cab.objects.get(q['m_PathID']) and cab.objects[q['m_PathID']].read_typetree().get('m_Name')==tree['m_Name']+'__opaque_coverage' for q in rt['m_Materials'] if not q['m_FileID']):
                continue
            if material.path_id not in cache['materials']:
                tp=dict(tree['m_SavedProperties']['m_TexEnvs'])['_MainTex']['m_Texture']
                if tp['m_FileID'] or not tp['m_PathID']:raise ValueError('透明材质缺少可用的原始贴图')
                texture=cab.objects[tp['m_PathID']]
                if texture.path_id not in cache['textures']:
                    rgba=np.array(texture.read().image.convert('RGBA'))
                    opaque=None;color=texture
                    if np.any(rgba[...,3]==255):
                        opaque=clone(texture,texture.read_typetree());tex=opaque.read()
                        tex.m_Name+='__opaque_coverage';tex.set_image(Image.fromarray(opaque_pixels(rgba)),target_format=TextureFormat.RGBA32,mipmap_count=1)
                        # Filtering a binary depth mask would let partially covered
                        # texels write depth again. Color keeps the original filter.
                        tex.m_TextureSettings.m_FilterMode=0;save(opaque,tex)
                        # Opaque pixels must not be drawn again in the late pass:
                        # they would overwrite translucent surfaces already in front.
                        color=clone(texture,texture.read_typetree());tex=color.read()
                        tex.m_Name+='__blended_coverage';tex.set_image(Image.fromarray(blended_pixels(rgba)),target_format=TextureFormat.RGBA32,mipmap_count=1);save(color,tex)
                    cache['textures'][texture.path_id]=(opaque,color)
                opaque,color=cache['textures'][texture.path_id]
                if shader.path_id not in cache['shaders']:
                    solid=copy.deepcopy(st);solid['m_ParsedForm']['m_Name']=name.replace(PREFIX,OPAQUE_PREFIX,1)
                    for sub in st['m_ParsedForm']['m_SubShaders']:
                        for render_pass in sub['m_Passes']:render_pass['m_State']['zWrite'].update(val=0.,name='<noninit>')
                    save(shader,st)
                    for sub in solid['m_ParsedForm']['m_SubShaders']:
                        for render_pass in sub['m_Passes']:render_pass['m_State']['zWrite'].update(val=1.,name='<noninit>')
                    cache['shaders'][shader.path_id]=clone(shader,solid)
                solid_material=None
                if opaque is not None:
                    solid_tree=copy.deepcopy(tree);solid_tree.update(m_Name=tree['m_Name']+'__opaque_coverage',m_CustomRenderQueue=2450,m_Shader=ptr(cache['shaders'][shader.path_id]))
                    dict(solid_tree['m_SavedProperties']['m_TexEnvs'])['_MainTex']['m_Texture']=ptr(opaque)
                    solid_material=clone(material,solid_tree)
                    dict(tree['m_SavedProperties']['m_TexEnvs'])['_MainTex']['m_Texture']=ptr(color)
                    save(material,tree)
                cache['materials'][material.path_id]=solid_material
                proof.append(dict(material=tree['m_Name'],color_queue=3000,color_zwrite=False,opaque_queue=2450 if solid_material else None,opaque_zwrite=bool(solid_material),source_alpha_unchanged=True))
                changed=True
            solid_material=cache['materials'][material.path_id]
            if solid_material is not None:pairs.append((slot,ptr(solid_material)))
        if not pairs:continue
        if mesh.path_id in cache['meshes']:
            original_count=cache['meshes'][mesh.path_id]
            if len(rt['m_Materials'])!=original_count:raise ValueError('共享透明网格的材质布局不一致')
            rt['m_Materials'].extend(p for _,p in pairs);save(renderer,rt)
        else:
            cache['meshes'][mesh.path_id]=len(mt['m_SubMeshes'])
            mt,rt=append_draws(mt,rt,pairs);save(mesh,mt);save(renderer,rt)
    if not changed:return raw,proof
    for asset in [o for o in env.objects if o.type.name=='AssetBundle']:
        added=caches.get(id(asset.assets_file),{}).get('added',[])
        if not added:continue
        tree=asset.read_typetree()
        for _,row in tree['m_Container']:
            refs=tree['m_PreloadTable'][row['preloadIndex']:row['preloadIndex']+row['preloadSize']]+added
            row['preloadIndex']=len(tree['m_PreloadTable']);row['preloadSize']=len(refs);tree['m_PreloadTable'].extend(refs)
        save(asset,tree)
    return env.file.save(),proof


def finalize(path):
    path=Path(path);proof=[];temporary=path.with_suffix('.coverage.tmp')
    try:
        with zipfile.ZipFile(path) as src,zipfile.ZipFile(temporary,'w',zipfile.ZIP_DEFLATED,6) as dst:
            for name in src.namelist():
                data=src.read(name)
                if name.endswith(('hair.unity3d','hair_accessory.unity3d','outfit.unity3d')):
                    data,rows=bundle(data);proof.extend(dict(bundle=name,**r) for r in rows)
                dst.writestr(name,data)
        temporary.replace(path)
    finally:
        if temporary.exists():temporary.unlink()
    path.with_name('transparency-coverage.json').write_text(json.dumps(dict(materials=proof,source_geometry_unchanged=True,policy='opaque coverage first, original alpha color second'),indent=2),encoding='utf8')
    return proof
