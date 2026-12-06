"""Body-only resource authoring for UncensorSelector; no custom MonoBehaviour."""
import copy,hashlib,zlib
from pathlib import Path
import numpy as np
import UnityPy
from UnityPy.enums import TextureFormat
from PIL import Image
from .modern_assets import save,ptr

def geometry(mt,rt,m,names):
    if 'm_Skin' not in mt:
        from .modern_mesh import geometry as modern
        modern(mt,rt,m,names);return
    v=m['vertices'];n=len(v)
    if n>=65536:raise ValueError('Body bridge exceeds mesh index limit')
    aux=m.get('aux',{});values={0:v['v'][:,:3],1:v['v'][:,3:6],3:v['v'][:,6:8],7:np.tile([1.,0.,0.,-1.],(n,1))}
    for name,channel in [('colors',2),('uv1',4),('uv2',5),('tangents',7)]:
        if len(aux.get(name,[])):
            if len(aux[name])!=n:raise ValueError('Native body auxiliary vertex count changed')
            values[channel]=aux[name]
    # Unity can repack vertex declarations while loading. Use canonical channel
    # order, not appended UV/color fields with non-monotonic offsets.
    channels=[dict(stream=0,offset=0,format=0,dimension=0) for _ in range(8)];offset=0
    for channel,array in sorted(values.items()):
        channels[channel].update(offset=offset,dimension=array.shape[1]);offset+=array.shape[1]*4
    data=np.concatenate([a for _,a in sorted(values.items())],axis=1).astype('<f4')
    mt['m_VertexData']=dict(m_CurrentChannels=sum(1<<i for i,c in enumerate(channels) if c['dimension']),m_VertexCount=n,m_Channels=channels,m_DataSize=data.tobytes())
    mt['m_Skin']=[{**{'boneIndex['+str(j)+']':int(r['ids'][j]) for j in range(4)},**{'weight['+str(j)+']':float(r['weights'][j]) for j in range(4)}} for r in v]
    mt['m_BindPose']=[{f'e{r}{c}':float(a[r,c]) for r in range(4) for c in range(4)} for a in m['binds']]
    mt['m_BoneNameHashes']=[zlib.crc32(n.encode()) for n in names]
    xyz=lambda a:dict(zip('xyz',map(float,a)))
    lo=v['v'][:,:3].min(0);hi=v['v'][:,:3].max(0);bounds=dict(m_Center=xyz((lo+hi)/2),m_Extent=xyz((hi-lo)/2))
    mt['m_LocalAABB']=bounds;rt['m_AABB']=bounds;subs=[];buf=[];offset=0
    for tri in m['triangles']:
        low=int(tri.min()) if len(tri) else 0;high=int(tri.max()) if len(tri) else -1
        subs.append(dict(firstByte=offset,indexCount=len(tri),topology=0,firstVertex=low,vertexCount=high-low+1,localAABB=bounds))
        buf.append(np.asarray(tri,dtype='<u2').tobytes());offset+=len(tri)*2
    mt['m_SubMeshes']=subs;mt['m_IndexBuffer']=b''.join(buf)
    if m['shapes']:raise ValueError('Unexpected body bridge expression channels')
    mt['m_Shapes']=dict(vertices=[],shapes=[],channels=[],fullWeights=[]);rt['m_BlendShapeWeights']=[]

def rename_bundle(env,path,token):
    for obj in env.objects:
        if obj.type.name=='AssetBundle':
            t=obj.read_typetree();t['m_Name']=path;t['m_AssetBundleName']=path;save(obj,t)
    for old,cab in list(env.file.files.items()):
        name='CAB-'+hashlib.sha256((token+':'+old).encode()).hexdigest()[:32]
        del env.file.files[old];env.file.files[name]=cab;cab.name=name
    return env.file.save()

def empty_body(raw,path,token):
    env=UnityPy.load(raw)
    for obj in env.objects:
        if obj.type.name!='Mesh':continue
        t=obj.read_typetree();t['m_IndexBuffer']=b''
        for sub in t['m_SubMeshes']:sub.update(firstByte=0,indexCount=0,firstVertex=0,vertexCount=0)
        if t['m_Name'].startswith('PM51_body'):t['m_Name']='PM54_source_only_'+token
        save(obj,t)
    return rename_bundle(env,path,token)

def fitted_body(raw,path,token,body,patch,names,atlas,overlay,face_raw,face_slot,game):
    env=UnityPy.load(raw);bundle=next(o for o in env.objects if o.type.name=='AssetBundle');cab=bundle.assets_file;counter=max(cab.objects)+1
    face_env=UnityPy.load(face_raw)
    face_renderer=next(o.read() for o in face_env.objects if o.type.name=='SkinnedMeshRenderer' and o.read().m_Mesh.read().m_Name.startswith('PM51_face'))
    source_material=face_renderer.m_Materials[face_slot].deref()
    def clone(source,tree):
        nonlocal counter
        obj=copy.copy(source);obj.path_id=counter;counter+=1;obj.data=None;obj.assets_file=cab
        typ=source.serialized_type
        idx=next((i for i,t in enumerate(cab.types) if (t.class_id,t.script_id,t.old_type_hash)==(typ.class_id,typ.script_id,typ.old_type_hash)),None)
        if idx is None:idx=len(cab.types);cab.types.append(copy.copy(typ))
        obj.type_id=idx;obj.serialized_type=cab.types[idx];cab.objects[obj.path_id]=obj;save(obj,tree);return obj
    def register(obj,name):
        t=bundle.read_typetree();table=t['m_PreloadTable'];start=len(table);table.append(ptr(obj))
        t['m_Container'].append((name.lower(),dict(preloadIndex=start,preloadSize=1,asset=ptr(obj))));save(bundle,t)
    template=next(o for o in env.objects if o.type.name=='Texture2D' and o.read().m_Width>=64)
    def image_object(name,pixels):
        obj=clone(template,{**template.read_typetree(),'m_Name':name});tex=obj.read()
        tex.set_image(Image.fromarray(pixels,'RGBA'),target_format=TextureFormat.RGBA32)
        save(obj,tex)
        if name=='pm54_neck_color':
            tree=obj.read_typetree();settings=tree.get('m_TextureSettings',{})
            for key in ('m_WrapMode','m_WrapU','m_WrapV','m_WrapW'):
                if key in settings:settings[key]=1 # clamp: never blend top and bottom atlas rows
            settings['m_FilterMode']=1;save(obj,tree)
        register(obj,name);return obj
    over=image_object('pm54_body_color',overlay);bridge_tex=image_object('pm54_neck_color',atlas)
    def relocate(tree,source_cab,local):
        def visit(value):
            if isinstance(value,dict):
                if set(value)=={'m_FileID','m_PathID'} and value['m_PathID']:
                    if value['m_FileID']==0:
                        if value['m_PathID'] not in local:raise ValueError('Unsupported source skin material dependency')
                        value['m_PathID']=local[value['m_PathID']]
                    else:
                        external=source_cab.externals[value['m_FileID']-1]
                        idx=next((i for i,e in enumerate(cab.externals) if e.path==external.path),None)
                        if idx is None:idx=len(cab.externals);cab.externals.append(copy.copy(external))
                        value['m_FileID']=idx+1
                else:
                    for v in value.values():visit(v)
            elif isinstance(value,(list,tuple)):
                for v in value:visit(v)
        visit(tree)
    from .neck_layers import transition_shader_tree
    builtins=UnityPy.load(str(Path(game)/'CharaStudio_Data/Resources/unity_builtin_extra'))
    shader=next((o for o in builtins.objects if o.type.name=='Shader' and o.read_typetree().get('m_ParsedForm',{}).get('m_Name')=='UI/Default'),None)
    if shader is None:raise ValueError('游戏内置透明混合 shader 不存在，无法生成身体颈部光照过渡')
    st=transition_shader_tree(shader.read_typetree(),'PMX2KK/NeckColorTransition/'+hashlib.sha256(token.encode()).hexdigest()[:12]);relocate(st,shader.assets_file,{})
    shader_copy=clone(shader,st)
    renderers=[o for o in env.objects if o.type.name=='SkinnedMeshRenderer' and o.read().m_GameObject.read().m_Name=='o_body_a' and o.read().m_Mesh.read().m_Name.startswith('PM51_body')]
    if not renderers:raise ValueError('Native body renderer missing')
    for renderer in renderers:
        r=renderer.read_typetree();mesh=renderer.read().m_Mesh.deref();mt=mesh.read_typetree()
        geometry(mt,r,body,names);mt['m_Name']='PM51_body_'+token;save(mesh,mt);save(renderer,r)
        body_go=renderer.read().m_GameObject.deref();body_tr=next(p.component.deref() for p in body_go.read().m_Component if p.component.deref().type.name=='Transform')
        go=clone(body_go,{**body_go.read_typetree(),'m_Name':'PM54_NeckBridge','m_Component':[]})
        tr=clone(body_tr,{**body_tr.read_typetree(),'m_GameObject':ptr(go),'m_Father':ptr(body_tr),'m_Children':[],
                           'm_LocalPosition':dict(x=0.,y=0.,z=0.),'m_LocalRotation':dict(x=0.,y=0.,z=0.,w=1.),'m_LocalScale':dict(x=1.,y=1.,z=1.)})
        parent=body_tr.read_typetree();parent['m_Children'].append(ptr(tr));save(body_tr,parent)
        material=source_material;mat=material.read_typetree();mat['m_Name']='PM54_NeckBridge_material'
        mat['m_Shader']=ptr(shader_copy);mat['m_ShaderKeywords']='';mat['m_CustomRenderQueue']=3000
        mat['m_SavedProperties']['m_TexEnvs']=[(prop,slot) for prop,slot in mat['m_SavedProperties']['m_TexEnvs'] if prop=='_MainTex']
        mat['m_SavedProperties']['m_Floats']=[('_StencilComp',8.),('_Stencil',0.),('_StencilOp',0.),('_StencilWriteMask',255.),('_StencilReadMask',255.),('_ColorMask',15.),('_UseUIAlphaClip',0.)]
        mat['m_SavedProperties']['m_Colors']=[('_Color',dict(r=1.,g=1.,b=1.,a=1.)),('_ClipRect',dict(r=-1e6,g=-1e6,b=1e6,a=1e6)),('_TextureSampleAdd',dict(r=0.,g=0.,b=0.,a=0.))]
        for prop,slot in mat['m_SavedProperties']['m_TexEnvs']:
            if prop=='_MainTex':slot['m_Texture']=ptr(bridge_tex)
        mat=clone(material,mat)
        r=renderer.read_typetree();r['m_GameObject']=ptr(go);r['m_Materials']=[ptr(mat)]
        # UncensorSelector remaps the bone palette, but does not remap rootBone.
        # A prefab hand/root pointer gives the tiny bridge the wrong culling box.
        r['m_RootBone']=ptr();r['m_UpdateWhenOffscreen']=True
        mt=mesh.read_typetree();geometry(mt,r,patch,names);mt['m_Name']='PM54_neck_'+token
        pm=clone(mesh,mt);r['m_Mesh']=ptr(pm);pr=clone(renderer,r)
        g=go.read_typetree();g['m_Component']=[dict(component=ptr(tr)),dict(component=ptr(pr))];save(go,g)
    return rename_bundle(env,path,token)
