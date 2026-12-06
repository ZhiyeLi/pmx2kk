"""Move source skin triangles to a head-owned renderer with original materials."""
import copy
import numpy as np
import UnityPy
from .modern_assets import save,ptr
from .body_bundle import geometry

def move(face_raw,outfit_raw,recovered,face_names,proof):
    if not proof['source_skin_triangles']:return face_raw,outfit_raw
    head=UnityPy.load(face_raw);outfit=UnityPy.load(outfit_raw)
    renderer=next(o for o in head.objects if o.type.name=='SkinnedMeshRenderer' and o.read().m_Mesh.read().m_Name.startswith('PM51_face'))
    cloth=[o for o in outfit.objects if o.type.name=='SkinnedMeshRenderer' and o.read().m_Mesh.read().m_Name.startswith('PM51_outfit')]
    if not cloth:raise ValueError('Missing source outfit for head-skin recovery')
    cab=renderer.assets_file;counter=max(cab.objects)+1;copied={}
    def clone(source,tree):
        nonlocal counter
        obj=copy.copy(source);obj.path_id=counter;counter+=1;obj.data=None;obj.assets_file=cab;typ=source.serialized_type
        idx=next((i for i,t in enumerate(cab.types) if (t.class_id,t.script_id,t.old_type_hash)==(typ.class_id,typ.script_id,typ.old_type_hash)),None)
        if idx is None:idx=len(cab.types);cab.types.append(copy.copy(typ))
        obj.type_id=idx;obj.serialized_type=cab.types[idx];cab.objects[obj.path_id]=obj;save(obj,tree);return obj
    def dependency(source):
        key=(id(source.assets_file),source.path_id)
        if key in copied:return copied[key]
        tree=source.read_typetree();obj=clone(source,tree);copied[key]=obj
        def relocate(v):
            if isinstance(v,dict):
                if set(v)=={'m_FileID','m_PathID'} and v['m_PathID']:
                    if v['m_FileID']==0:
                        target=dependency(source.assets_file.objects[v['m_PathID']]);v.update(ptr(target))
                    else:
                        ext=source.assets_file.externals[v['m_FileID']-1];idx=next((i for i,e in enumerate(cab.externals) if e.path==ext.path),None)
                        if idx is None:idx=len(cab.externals);cab.externals.append(copy.copy(ext))
                        v['m_FileID']=idx+1
                else:
                    for value in v.values():relocate(value)
            elif isinstance(v,(list,tuple)):
                for value in v:relocate(value)
        relocate(tree);save(obj,tree)
        if source.type.name=='Texture2D' and tree.get('m_StreamData',{}).get('size'):
            from UnityPy.enums import TextureFormat
            tex=obj.read();tex.set_image(source.read().image,target_format=TextureFormat.RGBA32);save(obj,tex)
        return obj
    materials=[]
    for slot in proof['source_material_slots']:
        mat=dependency(cloth[0].read().m_Materials[slot].deref());t=mat.read_typetree();t['m_Name']='PMX2KK_face_restored_'+str(slot);save(mat,t);materials.append(ptr(mat))
    source_go=renderer.read().m_GameObject.deref();source_tr=next(p.component.deref() for p in source_go.read().m_Component if p.component.deref().type.name=='Transform')
    go=clone(source_go,{**source_go.read_typetree(),'m_Name':'PM55_SourceHeadSkin','m_Component':[]})
    tr=clone(source_tr,{**source_tr.read_typetree(),'m_GameObject':ptr(go),'m_Father':ptr(source_tr),'m_Children':[],
        'm_LocalPosition':dict(x=0.,y=0.,z=0.),'m_LocalRotation':dict(x=0.,y=0.,z=0.,w=1.),'m_LocalScale':dict(x=1.,y=1.,z=1.)})
    parent=source_tr.read_typetree();parent['m_Children'].append(ptr(tr));save(source_tr,parent)
    source_mesh=renderer.read().m_Mesh.deref();mt=source_mesh.read_typetree();rt=renderer.read_typetree()
    geometry(mt,rt,recovered,face_names);mt['m_Name']='PM55_headskin_restored';mesh=clone(source_mesh,mt)
    rt.update(m_GameObject=ptr(go),m_Mesh=ptr(mesh),m_Materials=materials);new_renderer=clone(renderer,rt)
    tree=go.read_typetree();tree['m_Component']=[dict(component=ptr(tr)),dict(component=ptr(new_renderer))];save(go,tree)
    edited=set()
    for r in cloth:
        mesh=r.read().m_Mesh.deref()
        if mesh.path_id in edited:continue
        edited.add(mesh.path_id);mt=mesh.read_typetree();dtype='<u4' if mt.get('m_IndexFormat',0) else '<u2';size=np.dtype(dtype).itemsize;buf=[];offset=0
        original=bytes(mt['m_IndexBuffer'])
        for i,sub in enumerate(mt['m_SubMeshes']):
            tri=np.frombuffer(original,dtype=dtype,count=sub['indexCount'],offset=sub['firstByte']).reshape(-1,3)
            remove=set(proof['outfit_removed_triangles'][i]);keep=tri[[j not in remove for j in range(len(tri))]]
            sub.update(firstByte=offset,indexCount=keep.size,firstVertex=int(keep.min()) if keep.size else 0,vertexCount=int(np.ptp(keep))+1 if keep.size else 0)
            buf.append(keep.tobytes());offset+=keep.size*size
        mt['m_IndexBuffer']=b''.join(buf);save(mesh,mt)
    return head.file.save(),outfit.file.save()
