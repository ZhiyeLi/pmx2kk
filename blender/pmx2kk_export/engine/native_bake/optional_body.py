"""Build a source-only pack plus an optional, per-character native body pack."""
import copy,hashlib,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from PIL import Image
from card import read_card,write_card,unpack,pack
from . import mesh_payload as mp
from .body_color import source_samples,boundary_trends,normalized_body,brightest_skin
from .body_bridge import plan,build
from .body_bundle import empty_body,fitted_body

def source_only(workspace,output,display_name='',overrides=None):
    B=Path(workspace);out=Path(output);out.mkdir(parents=True,exist_ok=True)
    spec=json.loads((B/'assets/assets.json').read_text());key=spec['key']+'n51'
    with zipfile.ZipFile(B/'output/Character.zipmod') as src:contents={n:src.read(n) for n in src.namelist()}
    contents.update(overrides or {})
    manifest=ET.fromstring(contents['manifest.xml']);guid=manifest.findtext('guid')+'.source';path='abdata/chara/pmx2kk/'+key+'/body.unity3d'
    us=manifest.find('KK_UncensorSelector');us.clear();entry=ET.SubElement(us,'body')
    for tag,value in [('guid',guid),('displayName','PMX2KK · 原始模型 · '+(display_name or manifest.findtext('name'))),('sex','Female'),('allowRandom','False')]:ET.SubElement(entry,tag).text=value
    oo=ET.SubElement(entry,'oo_base');ET.SubElement(oo,'file').text=path.removeprefix('abdata/');ET.SubElement(oo,'asset').text='p_cf_body_00'
    contents['manifest.xml']=ET.tostring(manifest,encoding='utf-8',xml_declaration=True);contents[path]=empty_body(contents[path],path.removeprefix('abdata/'),guid)
    with zipfile.ZipFile(out/'Character.zipmod','w',zipfile.ZIP_DEFLATED,6) as z:
        for name,data in contents.items():z.writestr(name,data)
    card=read_card(B/'output/Character.png');ext=unpack(card['blocks']['KKEx']);ext['com.deathweasel.bepinex.uncensorselector'][1]['BodyGUID']=guid;card['blocks']['KKEx']=pack(ext);write_card(card,out/'Character.png')
    return dict(source_guid=guid,custom_runtime_required=False,body_generated=False)

def generate(workspace,job,output,with_body=True,game=None):
    B=Path(workspace);job=Path(job);out=Path(output);out.mkdir(parents=True,exist_ok=True)
    display_name=json.loads((job/'recipe.json').read_text(encoding='utf8'))['name']
    spec=json.loads((B/'assets/assets.json').read_text());items={i['kind']:i for i in spec['items']}
    scene=json.loads((B/'standard/capture/scene.json').read_text());nodes={n['name']:n for n in scene['nodes']}
    world=lambda name:np.array(nodes[name]['world']).reshape(4,4,order='F')
    face=mp.read(items['face']['file']);body=mp.read(items['body']['file']);head_source=json.loads((job/'source-head-build.json').read_text())
    head_hash=hashlib.sha256(Path(items['face']['file']).read_bytes()).hexdigest()
    cheeks=[world('cf_J_CheekLow_s_'+side)[:3,3] for side in ('L','R')]
    tri,colors,target,seeds,color_evidence=source_samples(face,head_source['parts'],items['face']['textures'],cheeks)
    skin_surfaces=[(face['triangles'][i+1].reshape(-1,3),items['face']['textures'][i+1]) for i,part in enumerate(head_source['parts']) if part['role']=='FACE']
    if with_body:
        target,brightest=brightest_skin(face,head_source['parts'],items['face']['textures'],seeds,target)
    from .head_recovery import recover
    from .head_recovery_bundle import move
    original_face_vertices=len(face['vertices']);original_shapes=face['shapes']
    outfit=mp.read(items['outfit']['file']);hair=mp.read(items['hair']['file'])
    recovered,combined,tri,colors,recovery=recover(face,tri,outfit,hair['vertices']['v'][:,:3],items['outfit']['textures'],colors)
    skin_surfaces.extend((t.reshape(-1,3)+original_face_vertices,items['outfit']['textures'][slot]) for t,slot in zip(recovered['triangles'],recovery['source_material_slots']))
    recovered['binds']=face['binds'].copy();recovered['vertices']['ids']=0;recovered['vertices']['weights']=0
    recovered['vertices']['ids'][:,0]=items['face']['bones'].index('cf_J_N_FaceRoot');recovered['vertices']['weights'][:,0]=1
    combined['shapes']=[(n,w,np.concatenate([d,np.zeros((len(recovered['vertices']),3))])) for n,w,d in original_shapes]
    face=combined;mp.write(out/'recovered-head.bin',recovered)
    prefix='abdata/chara/pmx2kk/'+spec['key']+'n51/';face_path=prefix+'face.unity3d';outfit_path=prefix+'outfit.unity3d'
    with zipfile.ZipFile(B/'output/Character.zipmod') as src:contents={n:src.read(n) for n in src.namelist()}
    contents[face_path],contents[outfit_path]=move(contents[face_path],contents[outfit_path],recovered,items['face']['bones'],recovery)
    from .skin_materials import source_skin_ids,synchronize
    skin_ids=source_skin_ids(json.loads((job/'inspect.json').read_text(encoding='utf8')))
    face_slot=next(i+1 for i,p in enumerate(head_source['parts']) if p['role']=='FACE')
    contents[face_path],contents[outfit_path],lighting=synchronize(contents[face_path],contents[outfit_path],skin_ids,face_slot)
    recovery['source_skin_lighting']=lighting
    if not with_body:
        proof=source_only(B,out,display_name,{p:contents[p] for p in (face_path,outfit_path)})
        proof.update(head_recovery=recovery,original_face_vertices=original_face_vertices)
        (out/'optional-body.json').write_text(json.dumps(proof,indent=2),encoding='utf8');return proof
    # Resource correspondence requires the unextended native vertex/UV order.
    # Complete it before the neck cut or lighting loft appends any vertices;
    # otherwise the exact native-mesh check rejects every rebuilt neckline.
    if game is None:raise ValueError('生成完整身体需要当前转换环境目录')
    from .body_detail import transfer
    body,detail_proof=transfer(body,items['body']['bones'],game)
    worlds=[world(n) for n in items['body']['bones']];profile=json.loads((job/'auto-abmx.json').read_text())
    try:p=plan(body,worlds,items['body']['bones'],face,tri,world('cf_j_neck')[:3,3],world('cf_j_head')[:3,3],np.array(profile['neck_fit']['ring_vertices']))
    except ValueError as exc:raise ValueError(str(exc)+'；可取消高级设置中的“附带可选 KK 身体包”以独立导出原始模型') from exc
    if p['partial']:raise ValueError('恢复原始皮肤后仍没有可靠的完整颈口；请检查头部材质分类，或取消“附带可选 KK 身体包”以独立导出原始模型')
    body=p['body']
    slopes,paths=boundary_trends(face['vertices']['v'][:,:3],tri,colors,seeds,p['upper'])
    slope_map={int(i):s for i,s in zip(p['upper'],slopes)}
    sample_ids=np.unique(p['kept'][(p['points'][p['kept'],1].max(1)>world('cf_j_neck')[1,3]-.15*p['width'])])
    if len(sample_ids)<3:sample_ids=p['lower']
    with Image.open(items['body']['textures'][0]) as im:overlay,color_fit=normalized_body(im,target,body['vertices']['v'][sample_ids,6:8])
    retained,patch,atlas,proof=build(body,worlds,items['body']['bones'],face,p,colors,slope_map,overlay,skin_surfaces)
    from .neck_layers import native_base,color_layer
    retained=native_base(retained,patch,p,proof);atlas=color_layer(atlas)
    proof['body_detail']=detail_proof
    Image.fromarray(atlas).save(out/'neck-atlas.png');Image.fromarray(overlay).save(out/'body-overlay.png')
    mp.write(out/'neck.bin',patch);mp.write(out/'body.bin',retained)
    manifest=ET.fromstring(contents['manifest.xml']);base_guid=manifest.findtext('guid');base_key=spec['key']+'n51'
    body_path='abdata/chara/pmx2kk/'+base_key+'/body.unity3d';raw=contents[body_path]
    source_guid=base_guid+'.source';body_guid=base_guid+'.optional_body';resource='chara/pmx2kk/'+spec['key']+'body54/body.unity3d'
    us=manifest.find('KK_UncensorSelector');us.clear();entry=ET.SubElement(us,'body')
    for tag,value in [('guid',source_guid),('displayName','PMX2KK · 原始模型 · '+display_name),('sex','Female'),('allowRandom','False')]:ET.SubElement(entry,tag).text=value
    oo=ET.SubElement(entry,'oo_base');ET.SubElement(oo,'file').text=body_path.removeprefix('abdata/');ET.SubElement(oo,'asset').text='p_cf_body_00'
    contents['manifest.xml']=ET.tostring(manifest,encoding='utf-8',xml_declaration=True)
    contents[body_path]=empty_body(raw,body_path.removeprefix('abdata/'),source_guid)
    companion=ET.Element('manifest',{'schema-ver':'1'})
    for tag,value in [('guid',body_guid),('name',manifest.findtext('name')+' Optional KK body'),('version',manifest.findtext('version')),('author',manifest.findtext('author') or 'PMX2KK'),('description','Second-stage body neck bridge; supported bright source skin color. Authored head skin is restored separately without repainting.')]:ET.SubElement(companion,tag).text=value
    if manifest.find('game') is not None:ET.SubElement(companion,'game').text=manifest.findtext('game')
    entry=ET.SubElement(ET.SubElement(companion,'KK_UncensorSelector'),'body')
    for tag,value in [('guid',body_guid),('displayName','PMX2KK · KK 身体 · '+display_name),('sex','Female'),('allowRandom','False')]:ET.SubElement(entry,tag).text=value
    oo=ET.SubElement(entry,'oo_base')
    for tag,value in [('file',resource),('asset','p_cf_body_00'),('additionalPart','PM54_NeckBridge'),('uncensorOverlay','pm54_body_color')]:ET.SubElement(oo,tag).text=value
    face_raw=contents['abdata/chara/pmx2kk/'+base_key+'/face.unity3d']
    face_slot=next(i+1 for i,p in enumerate(head_source['parts']) if p['role']=='FACE')
    optional_raw=fitted_body(raw,resource,body_guid,retained,patch,items['body']['bones'],atlas,overlay,face_raw,face_slot,game)
    def archive(path,files):
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,6) as z:
            for name,data in files.items():z.writestr(name,data)
    archive(out/'Character.zipmod',contents)
    archive(out/'Character-KKBody.zipmod',{'manifest.xml':ET.tostring(companion,encoding='utf-8',xml_declaration=True),'abdata/'+resource:optional_raw})
    for name,guid in [('Character.png',source_guid),('Character-KKBody.png',body_guid)]:
        card=read_card(B/'output/Character.png');ext=unpack(card['blocks']['KKEx']);ext['com.deathweasel.bepinex.uncensorselector'][1]['BodyGUID']=guid
        card['blocks']['KKEx']=pack(ext);write_card(card,out/name)
    assert hashlib.sha256(Path(items['face']['file']).read_bytes()).hexdigest()==head_hash
    with zipfile.ZipFile(out/'Character.zipmod') as z:
        original=(B/'output/Character.zipmod')
        with zipfile.ZipFile(original) as prior:
            for name in z.namelist():
                if name not in ('manifest.xml',body_path,face_path,outfit_path):assert z.read(name)==prior.read(name),name
    proof.update(cheeks=color_evidence,body_color=color_fit,brightest_skin=brightest,head_recovery=recovery,original_face_vertices=original_face_vertices,source_boundary_paths=paths,body_generated=True,secondary_neck_bridge_only=True,
                 body_attributes_file=str(out/'body.bin.aux'),
                 lower_join=[dict(patch=int(proof['lower_indices'][i]),body=int(v)) for i,v in enumerate(p['lower'])],
                 upper_join=[dict(patch=int(proof['upper_indices'][i]),face=int(v)) for i,v in enumerate(p['anchors']) if v>=0],
                 source_edge_expression_max_m=float(max(np.linalg.norm(d[p['upper']],axis=1).max() for _,_,d in face['shapes'])),
                 shared_algorithm=True,per_character_resource=True,head_payload_sha256=head_hash,
                 source_guid=source_guid,body_guid=body_guid,custom_runtime_required=False)
    (out/'optional-body.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf8')
    return proof
