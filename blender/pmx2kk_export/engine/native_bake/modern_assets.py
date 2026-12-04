"""Author Unity 2019 hierarchies without SB3 cross-cabinet script cloning."""
import copy,json
from pathlib import Path
import numpy as np
import UnityPy
from .modern_mesh import geometry
from . import mesh_payload as mp

def ptr(obj=None):return dict(m_FileID=0,m_PathID=obj.path_id if obj else 0)

def save(obj,tree):
    # UnityPy save_typetree stages output but read() still reads the old stream.
    # Hierarchy construction must read the just-written parent/child references.
    from UnityPy.streams import EndianBinaryReader
    data=obj.save_typetree(tree);obj.reader=EndianBinaryReader(data,endian=obj.reader.endian)
    obj.byte_start=0;obj.byte_size=len(data)

def write(workspace,game,implant_template):
    spec=json.loads((Path(workspace)/'assets/assets.json').read_text());folder=Path(spec['bundle'])
    hair=UnityPy.load(str(folder/'hair.unity3d'))
    dynamic=next(o for o in hair.objects if o.type.name=='MonoBehaviour' and o.read().m_Script.read().m_ClassName=='DynamicBone')
    implant_env=UnityPy.load(str(implant_template))
    implant=next(o for o in implant_env.objects if o.type.name=='MonoBehaviour' and o.read().m_Script.read().m_ClassName=='BoneImplantProcess')
    for item in spec['items']:
        kind=item['kind']
        if kind=='face':continue
        path=folder/(kind+'.unity3d')
        env=UnityPy.load(str(Path(game)/'abdata/chara/oo_base.unity3d' if kind=='body' else path))
        bundle=next(o for o in env.objects if o.type.name=='AssetBundle');cab=bundle.assets_file
        counter=max([0]+list(cab.objects))+1;types={};scripts={}
        def clone(source,data):
            nonlocal counter
            obj=copy.copy(source);obj.path_id=counter;counter+=1;obj.assets_file=cab;obj.data=None
            key=(source.serialized_type.class_id,source.serialized_type.script_id,source.serialized_type.old_type_hash)
            if key not in types:
                existing=next((i for i,t in enumerate(cab.types) if (t.class_id,t.script_id,t.old_type_hash)==key),None)
                if existing is None:
                    typ=copy.copy(source.serialized_type);typ.type_dependencies=();typ.script_type_index=-1
                    for node in typ.node.traverse():
                        if node.m_RefTypeHash is None:node.m_RefTypeHash=0
                    existing=len(cab.types);cab.types.append(typ)
                types[key]=existing
            obj.type_id=types[key];obj.serialized_type=cab.types[obj.type_id];cab.objects[obj.path_id]=obj;save(obj,data)
            return obj
        def attach(source,go,changes):
            source_script=source.read().m_Script.deref();sd=source_script.read_typetree();key=(sd['m_ClassName'],sd['m_Namespace'],sd['m_AssemblyName'])
            if key not in scripts:
                # Serialize MonoScript with the target engine's own layout.
                template=dynamic.read().m_Script.deref();tree=template.read_typetree()
                for field in ('m_Name','m_ClassName','m_Namespace','m_AssemblyName','m_ExecutionOrder'):tree[field]=sd[field]
                scripts[key]=clone(template,tree)
            tree=source.read_typetree();tree.update(changes,m_GameObject=ptr(go),m_Script=ptr(scripts[key]),m_Enabled=1)
            obj=clone(source,tree)
            if obj.serialized_type.script_type_index<0:
                from UnityPy.files.SerializedFile import LocalSerializedObjectIdentifier
                ident=object.__new__(LocalSerializedObjectIdentifier);ident.local_serialized_file_index=0;ident.local_identifier_in_file=scripts[key].path_id
                obj.serialized_type.script_type_index=len(cab.script_types);cab.script_types.append(ident)
            gt=go.read_typetree();gt['m_Component'].append(dict(component=ptr(obj)));save(go,gt)
        if kind=='hair':
            for o in list(env.objects):
                if o.type.name=='MonoBehaviour' and o.read().m_Script.read().m_ClassName=='DynamicBone':
                    t=o.read_typetree();t['m_Root']=ptr();save(o,t)
        roots=[];additions={}
        for suffix in ('','_low'):
            before=set(cab.objects)
            name=('p_cf_body_00' if kind=='body' else 'p_'+spec['key']+'_'+kind)+suffix
            go=next(o for o in env.objects if o.type.name=='GameObject' and o.read().m_Name==name)
            root=next(p.component.deref() for p in go.read().m_Component if p.component.deref().type.name=='Transform')
            transforms={};renderers=[]
            def visit(t):
                data=t.read();g=data.m_GameObject.deref();transforms[g.read().m_Name]=t
                renderers.extend(p.component.deref() for p in g.read().m_Component if p.component.deref().type.name=='SkinnedMeshRenderer')
                for child in data.m_Children:visit(child.deref())
            visit(root)
            def frame(name,parent,local=None):
                parent=transforms[parent];g=go.read_typetree();g.update(m_Name=name,m_Component=[],m_IsActive=True);newgo=clone(go,g)
                t=root.read_typetree();t.update(m_GameObject=ptr(newgo),m_Children=[],m_Father=ptr(parent))
                mat=np.eye(4) if local is None else np.array(local).reshape(4,4,order='F')
                scale=np.linalg.norm(mat[:3,:3],axis=0);rot=mat[:3,:3]/scale
                # Stable quaternion extraction without an extra SciPy dependency.
                K=np.array([[rot[0,0]-rot[1,1]-rot[2,2],rot[0,1]+rot[1,0],rot[0,2]+rot[2,0],rot[2,1]-rot[1,2]],
                    [rot[0,1]+rot[1,0],rot[1,1]-rot[0,0]-rot[2,2],rot[1,2]+rot[2,1],rot[0,2]-rot[2,0]],
                    [rot[0,2]+rot[2,0],rot[1,2]+rot[2,1],rot[2,2]-rot[0,0]-rot[1,1],rot[1,0]-rot[0,1]],
                    [rot[2,1]-rot[1,2],rot[0,2]-rot[2,0],rot[1,0]-rot[0,1],np.trace(rot)]])/3
                _,vec=np.linalg.eigh(K);q=vec[:,-1]
                t.update(m_LocalPosition=dict(zip('xyz',map(float,mat[:3,3]))),m_LocalScale=dict(zip('xyz',map(float,scale))),m_LocalRotation=dict(zip('xyzw',map(float,q))))
                newt=clone(root,t);g['m_Component']=[dict(component=ptr(newt))];save(newgo,g)
                pt=parent.read_typetree();pt['m_Children'].append(ptr(newt));save(parent,pt);transforms[name]=newt
            anchor='cf_J_hairF_top' if kind=='hair' else 'cf_j_root'
            for bone in item['bones']:
                if not bone.startswith('PM51_') and bone not in transforms:frame(bone,anchor)
            for f in item['frames']:frame(f['name'],f['parent'],f['local'])
            for imp in item['implants']:
                src=transforms[imp['source']];dst=transforms[imp['target']]
                attach(implant,src.read().m_GameObject.deref(),dict(trfSrc=ptr(src),trfDst=ptr(dst)))
            for chain in item['chains']:
                tree=dynamic.read_typetree();tree['m_Root']=ptr(transforms[chain['root']]);tree['m_EndLength']=0
                for field,value in [('m_Damping','damping'),('m_Elasticity','elasticity'),('m_Stiffness','stiffness'),('m_Inert','inertia'),('m_Radius','radius')]:tree[field]=chain[value]
                for field in ('m_Colliders','m_Exclusions','m_notRolls'):tree[field]=[]
                for field in ('m_Gravity','m_Force'):tree[field]=dict(x=0.,y=0.,z=0.)
                for field in ('m_DampingDistrib','m_ElasticityDistrib','m_StiffnessDistrib','m_InertDistrib','m_RadiusDistrib'):
                    for point in tree[field]['m_Curve']:point['value']=1.
                attach(dynamic,transforms[chain['node']].read().m_GameObject.deref(),tree)
            selected=[r for r in renderers if (r.read().m_GameObject.read().m_Name=='o_body_a' if kind=='body' else r.read().m_Mesh.read().m_Name.startswith('PMX2KK_'+kind))]
            if not selected:raise ValueError('Missing modern renderer '+name)
            for renderer in selected:
                rt=renderer.read_typetree();mesh=renderer.read().m_Mesh.deref();mt=mesh.read_typetree()
                rt['m_Bones']=[ptr(transforms[n]) for n in item['bones']];mt['m_Name']='PM51_'+kind+'_'+spec['key']
                geometry(mt,rt,mp.read(item['file']),item['bones']);mesh.save_typetree(mt);renderer.save_typetree(rt)
            roots.append(go)
            additions[go.path_id]=[ptr(o) for i,o in cab.objects.items() if i not in before]
        tree=bundle.read_typetree();tree['m_Name']=tree['m_AssetBundleName']='chara/pmx2kk/'+spec['key']+'/'+kind+'.unity3d'
        # Include newly authored objects in the preload table for both prefabs.
        preload=tree['m_PreloadTable']
        for key,value in tree['m_Container']:
            added=additions.get(value['asset']['m_PathID'])
            if added is None:continue
            deps=preload[value['preloadIndex']:value['preloadIndex']+value['preloadSize']]+added
            value['preloadIndex']=len(preload);value['preloadSize']=len(deps);preload.extend(deps)
        bundle.save_typetree(tree);path.write_bytes(env.file.save());print('BUILT_MODERN',kind,flush=True)
