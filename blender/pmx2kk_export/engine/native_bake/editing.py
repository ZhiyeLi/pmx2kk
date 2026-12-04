"""Expose baked resources through standard accessory and Material Editor interfaces."""
import copy
import csv
import io
import json
from pathlib import Path
import numpy as np
import UnityPy
from .modern_assets import save, ptr
from card import read_card, write_card, unpack, pack, Reader, blob


def matrix(tree):
    q=tree['m_LocalRotation'];x,y,z,w=(q[k] for k in 'xyzw')
    r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    m=np.eye(4);m[:3,:3]=r@np.diag([tree['m_LocalScale'][k] for k in 'xyz'])
    m[:3,3]=[tree['m_LocalPosition'][k] for k in 'xyz'];return m


def transform(tree,m):
    scale=np.linalg.norm(m[:3,:3],axis=0);r=m[:3,:3]/scale
    if not np.allclose(r.T@r,np.eye(3),atol=2e-4):
        raise ValueError('Hair accessory transform contains shear')
    k=np.array([[r[0,0]-r[1,1]-r[2,2],r[0,1]+r[1,0],r[0,2]+r[2,0],r[2,1]-r[1,2]],
                [r[0,1]+r[1,0],r[1,1]-r[0,0]-r[2,2],r[1,2]+r[2,1],r[0,2]-r[2,0]],
                [r[0,2]+r[2,0],r[1,2]+r[2,1],r[2,2]-r[0,0]-r[1,1],r[1,0]-r[0,1]],
                [r[2,1]-r[1,2],r[0,2]-r[2,0],r[1,0]-r[0,1],np.trace(r)]])/3
    _,v=np.linalg.eigh(k)
    tree.update(m_LocalPosition=dict(zip('xyz',map(float,m[:3,3]))),
                m_LocalScale=dict(zip('xyz',map(float,scale))),
                m_LocalRotation=dict(zip('xyzw',map(float,v[:,-1]))))


def write(base,game,standard):
    B=Path(base);spec=json.loads((B/'assets/assets.json').read_text());folder=Path(spec['bundle']);key=spec['key']
    face_path=folder/'face.unity3d';face=UnityPy.load(str(face_path));materials=[]
    for obj in face.objects:
        if obj.type.name!='SkinnedMeshRenderer':continue
        r=obj.read()
        if not r.m_Mesh or not r.m_Mesh.read().m_Name.startswith('PM51_face_'):continue
        for i,p in enumerate(r.m_Materials):
            mat=p.deref();tree=mat.read_typetree();old=tree['m_Name']
            tree['m_Name']='PMX2KK_face_%02d_%s'%(i,key);save(mat,tree)
            materials.append(dict(slot=i,original_name=old,name=tree['m_Name'],texture_property='_MainTex'))
    if not materials:raise ValueError('Missing editable face materials')
    face_path.write_bytes(face.file.save())

    env=UnityPy.load(str(folder/'hair.unity3d'))
    template=UnityPy.load(str(Path(game)/'abdata/chara/ao_head_00.unity3d'))
    accessory=next(o for o in template.objects if o.type.name=='MonoBehaviour' and o.read().m_Script.read().m_ClassName=='ChaAccessoryComponent')
    bundle=next(o for o in env.objects if o.type.name=='AssetBundle');cab=bundle.assets_file
    counter=max([0]+list(cab.objects))+1
    def clone(source,tree):
        nonlocal counter
        obj=copy.copy(source);obj.path_id=counter;counter+=1;obj.assets_file=cab;obj.data=None
        typ=source.serialized_type
        idx=next((i for i,t in enumerate(cab.types) if (t.class_id,t.script_id,t.old_type_hash)==(typ.class_id,typ.script_id,typ.old_type_hash)),None)
        if idx is None:
            typ=copy.copy(typ);typ.script_type_index=-1;idx=len(cab.types);cab.types.append(typ)
        obj.type_id=idx;obj.serialized_type=cab.types[idx];cab.objects[obj.path_id]=obj;save(obj,tree);return obj
    scene=json.loads((Path(standard)/'scene.json').read_text());nodes={}
    for n in scene['nodes']:nodes.setdefault(n['name'],[]).append(n)
    parent=nodes.get('a_n_headtop',[])
    if len(parent)!=1:raise ValueError('Native head accessory anchor is ambiguous')
    parent_world=np.array(parent[0]['world']).reshape(4,4,order='F')
    item=next(i for i in spec['items'] if i['kind']=='hair')
    authored={f['name']:np.array(f['world']).reshape(4,4) for f in item['frames']}
    additions={}
    for suffix in ('','_low'):
        before=set(cab.objects)
        rootgo=next(o for o in env.objects if o.type.name=='GameObject' and o.read().m_Name=='p_'+key+'_hair'+suffix)
        root=next(p.component.deref() for p in rootgo.read().m_Component if p.component.deref().type.name=='Transform')
        frames=[];worlds={root.path_id:np.eye(4)};renderers=[]
        def visit(obj):
            t=obj.read_typetree();name=obj.read().m_GameObject.read().m_Name
            if obj!=root:
                world=worlds[t['m_Father']['m_PathID']]@matrix(t)
                if name in authored:world=authored[name]
                elif len(nodes.get(name,[]))==1:world=np.array(nodes[name][0]['world']).reshape(4,4,order='F')
                worlds[obj.path_id]=world
            frames.append(obj)
            renderers.extend(p.component.deref() for p in obj.read().m_GameObject.read().m_Component if p.component.deref().type.name=='SkinnedMeshRenderer')
            for child in obj.read().m_Children:visit(child.deref())
        visit(root)
        for obj in frames[1:]:
            t=obj.read_typetree();transform(t,np.linalg.inv(worlds[t['m_Father']['m_PathID']])@worlds[obj.path_id]);save(obj,t)
            go=obj.read().m_GameObject.deref();g=go.read_typetree()
            if not g['m_Name'].startswith('PM51_'):g['m_Name']='PM53_hair_'+g['m_Name'];save(go,g)
        old_children=root.read_typetree()['m_Children']
        def frame(name,parent,local):
            g=rootgo.read_typetree();g.update(m_Name=name,m_Component=[]);go=clone(rootgo,g)
            t=root.read_typetree();t.update(m_GameObject=ptr(go),m_Father=ptr(parent),m_Children=[]);transform(t,local);obj=clone(root,t)
            g['m_Component']=[dict(component=ptr(obj))];save(go,g)
            pt=parent.read_typetree();pt['m_Children'].append(ptr(obj));save(parent,pt);return obj
        rt=root.read_typetree();rt['m_Children']=[];save(root,rt)
        move=frame('N_move',root,np.eye(4));move2=frame('N_move2',move,np.eye(4));bind=frame('PMX2KK_hair_bind',move2,np.linalg.inv(parent_world))
        bt=bind.read_typetree();bt['m_Children']=old_children;save(bind,bt)
        for p in old_children:
            obj=cab.objects[p['m_PathID']];t=obj.read_typetree();t['m_Father']=ptr(bind);save(obj,t)
        script=accessory.read().m_Script.deref();copied_script=clone(script,script.read_typetree())
        tree=accessory.read_typetree();tree.update(m_GameObject=ptr(rootgo),m_Script=ptr(copied_script),rendNormal=[ptr(r) for r in renderers],rendAlpha=[],rendHair=[])
        for f in ('useColor01','useColor02','useColor03'):tree[f]=0
        cmp=clone(accessory,tree)
        if cab.version>=16 and cmp.serialized_type.script_type_index<0:
            from UnityPy.files.SerializedFile import LocalSerializedObjectIdentifier
            ident=object.__new__(LocalSerializedObjectIdentifier);ident.local_serialized_file_index=0;ident.local_identifier_in_file=copied_script.path_id
            cmp.serialized_type.script_type_index=len(cab.script_types);cab.script_types.append(ident)
        g=rootgo.read_typetree();g['m_Name']='p_'+key+'_hair_accessory'+suffix
        g['m_Component']=[p for p in g['m_Component'] if cab.objects[p['component']['m_PathID']].type.name!='MonoBehaviour']+[dict(component=ptr(cmp))]
        save(rootgo,g);additions[rootgo.path_id]=[ptr(o) for i,o in cab.objects.items() if i not in before]
    bt=bundle.read_typetree();bt['m_Name']=bt['m_AssetBundleName']='chara/pmx2kk/'+key+'/hair_accessory.unity3d'
    containers=[]
    for name,value in bt['m_Container']:
        if value['asset']['m_PathID'] not in additions:continue
        deps=bt['m_PreloadTable'][value['preloadIndex']:value['preloadIndex']+value['preloadSize']]+additions[value['asset']['m_PathID']]
        value['preloadIndex']=len(bt['m_PreloadTable']);value['preloadSize']=len(deps);bt['m_PreloadTable'].extend(deps)
        containers.append((name.replace('_hair','_hair_accessory'),value))
    bt['m_Container']=containers;save(bundle,bt);(folder/'hair_accessory.unity3d').write_bytes(env.file.save())
    report=dict(schema=1,hair_slot=0,parent='a_n_headtop',materials=materials)
    (B/'assets/editing.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    return report


def card_and_list(card,root,key,guid):
    ext=unpack(card['blocks']['KKEx']);refs=ext['com.bepis.sideloader.universalautoresolver'][1]['info']
    hair_ref=next(unpack(r) for r in refs if unpack(r)['Property']=='ChaFileHair.HairFront')
    hair_id=hair_ref['Slot'];newrefs=[]
    for raw in refs:
        row=unpack(raw)
        if row['Property']=='ChaFileHair.HairFront':continue
        newrefs.append(raw)
    custom=Reader(card['blocks']['Custom']);face=custom.blob();body=custom.blob();hair=unpack(custom.blob());hair['parts'][1]['id']=hair_id
    card['blocks']['Custom']=blob(face)+blob(body)+blob(pack(hair))
    coords=unpack(card['blocks']['Coordinate']);out=[]
    for index,data in enumerate(coords):
        c=Reader(data);clothes=c.blob();acs=unpack(c.blob());tail=c.s.read()
        part=acs['parts'][0];part.update(type=122,id=hair_id,parentKey='a_n_headtop',partsOfHead=True,hideCategory=0,hideTiming=0,noShake=hair['parts'][1].get('noShake',False))
        part['addMove']=[2,3,[[0.,0.,0.],[0.,0.,0.],[1.,1.,1.],[0.,0.,0.],[0.,0.,0.],[1.,1.,1.]]]
        out.append(blob(clothes)+blob(pack(acs))+tail)
        row=dict(hair_ref,ModID=guid,CategoryNo=122,Property='outfit%d.accessory0.id'%index);newrefs.append(pack(row))
    card['blocks']['Coordinate']=pack(out);ext['com.bepis.sideloader.universalautoresolver'][1]['info']=newrefs;card['blocks']['KKEx']=pack(ext)
    lists=root/'abdata/list/characustom/pmx2kk'/key
    # Empty native front hair avoids rendering a second copy of the accessory.
    path=lists/'hair.csv';lines=path.read_text(encoding='utf8').splitlines();table=list(csv.reader(lines[3:]));keys=table[0];row=dict(zip(keys,table[1]));row.update(MainAB='',MainData='')
    s=io.StringIO();s.write('\n'.join(lines[:3])+'\n');w=csv.writer(s,lineterminator='\n');w.writerow(keys);w.writerow([row[k] for k in keys]);path.write_text(s.getvalue(),encoding='utf8')
    # Keep the front resolver entry, now selecting the empty native hair item.
    newrefs.append(pack(dict(hair_ref,ModID=guid)));ext['com.bepis.sideloader.universalautoresolver'][1]['info']=newrefs;card['blocks']['KKEx']=pack(ext)
    keys=['ID','Kind','Possess','Name','MainManifest','MainAB','MainData','Parent','ThumbAB','ThumbTex']
    row=[hair_id,0,99,'PMX2KK Hair','abdata','chara/pmx2kk/'+key+'/hair_accessory.unity3d','p_'+key+'_hair_accessory','a_n_headtop','chara/pmx2kk/'+key+'/hair.unity3d','thumbnail']
    s=io.StringIO();s.write('122\n0\nAssets/Illusion/assetbundle/chara/list/characustom/00/ao_head_00.bytes\n');w=csv.writer(s,lineterminator='\n');w.writerow(keys);w.writerow(row);(lists/'hair-accessory.csv').write_text(s.getvalue(),encoding='utf8')
