"""Convert an owned reference snapshot into standard KK resource payloads.

No actor names, vertex IDs, or per-character offsets are baked into this algorithm.
The snapshots are calibration inputs, not a runtime dependency of the result.
"""
import json,struct,io,hashlib,zipfile,sys,shutil
from pathlib import Path,PureWindowsPath
import numpy as np
def prepare(base,source_mod,reference,standard,source_head_path,game):
 B=Path(base)
 REF=Path(reference);STD=Path(standard)
 ref=json.loads((REF/'scene.json').read_text());std=json.loads((STD/'scene.json').read_text())
 rn={n['path']:n for n in ref['nodes']};sn={n['path']:n for n in std['nodes']}
 standard_body_bones=set(next(m for m in std['meshes'] if m['path'].endswith('/o_body_a'))['bones'])
 def mat(n):return np.array(n['world']).reshape((4,4),order='F')
 def unique(nodes,name):
  rows=[n for n in nodes.values() if n['name']==name]
  if len(rows)!=1:raise ValueError((name,len(rows)))
  return rows[0]
 def loadmesh(path):
  data=bytearray(path.read_bytes());magic,nv,ns,nb,nsh=struct.unpack_from('<5i',data)
  assert magic==0x35324D50
  return data,nv,ns,nb,nsh
 out=B/'assets';out.mkdir(exist_ok=True);package=out/'package';package.mkdir(exist_ok=True)
 with zipfile.ZipFile(source_mod) as z:
  for entry in z.infolist():
   name=entry.filename;relative=PureWindowsPath(name)
   if relative.drive or relative.root or '..' in relative.parts or any(':' in p for p in relative.parts) or (entry.external_attr>>16)&0o170000==0o120000:
    raise ValueError('Invalid resource archive path: '+name)
   # This is a newly-created private directory with no archive-created links.
   # Keep the short alias in the I/O path; resolve() expands its long target.
   dst=package.joinpath(*relative.parts)
   if not name.endswith('/'):dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(z.read(name))
 bundle=next((package/'abdata/chara/pmx2kk').iterdir());key=bundle.name
 import UnityPy
 env=UnityPy.load(str(bundle/'face.unity3d'))
 runtime_config=json.loads(next(o.read().m_Script for o in env.objects if o.type.name=='TextAsset' and o.read().m_Name.startswith('pmx2kk_runtime')))
 physics_config=runtime_config['physics']
 if not runtime_config.get('preserveSourceHead'):raise ValueError('Source-head preservation descriptor missing; regenerate this export')
 head_source=json.loads(Path(source_head_path).read_text(encoding='utf8'))
 if head_source.get('head_preservation')!='SOURCE_HEAD_UNMODIFIED':raise ValueError('Source-head preservation contract missing')
 bend_limits={n['key']:float(n.get('bend_limit',-1)) for n in physics_config['nodes']}
 manifest=[]
 for kind,prefix in [('face','PMX2KK_SourceHead'),('body','PMX2KK_body'),('hair','PMX2KK_hair'),('outfit','PMX2KK_outfit')]:
  source=next(m for m in ref['meshes'] if m['name'].startswith(prefix))
  data,nv,ns,nb,nsh=loadmesh(REF/source['file']);assert nb==len(source['bones'])
  bind_offset=20+nv*64
  # Only referenced bone slots are needed. Unused legacy template slots get a valid native anchor.
  vertex=np.frombuffer(data,dtype=np.dtype([('v','<f4',(8,)),('ids','<i4',(4,)),('weights','<f4',(4,))]),count=nv,offset=20)
  used={int(i) for ids,ws in zip(vertex['ids'],vertex['weights']) for i,w in zip(ids,ws) if w>1e-8}
  allframes={};chains=[];implants=[];bones=[];source_skins=[];target_worlds=[]
  anchor_name='cf_J_hairF_top' if kind=='hair' else ('cf_J_N_FaceRoot' if kind=='face' else 'cf_j_root')
  anchor=unique(sn,anchor_name)
  def newframe(path):
   if path in allframes:return allframes[path]['name'],np.array(allframes[path]['world']).reshape((4,4))
   n=rn[path]
   if not n['name'].startswith('PMX2KK '):
    if kind=='hair':return anchor_name,mat(anchor)
    if path in sn and n['name'].startswith(('cf_j_','cf_s_','cf_d_','cf_n_')):return n['name'],mat(sn[path])
    return anchor_name,mat(anchor)
   parent_name,parent_world=newframe(n['parent'])
   name='PM51_'+hashlib.sha256((key+':'+kind+':'+path).encode()).hexdigest()[:20]
   world=mat(n);local=np.linalg.inv(parent_world)@world
   allframes[path]=dict(name=name,parent=parent_name,local=local.T.flatten().tolist(),world=world.flatten().tolist())
   if not rn[n['parent']]['name'].startswith('PMX2KK ') and kind=='outfit':implants.append(dict(source=name,target=parent_name))
   return name,world
  for i,path in enumerate(source['bones']):
   old=rn.get(path);oldbind=np.array(struct.unpack_from('<16f',data,bind_offset+i*64)).reshape((4,4),order='F')
   if i not in used or old is None:name,newworld=anchor_name,mat(anchor);oldworld=newworld
   else:
    oldworld=mat(old)
    if kind=='face':
     name=old['name'] if old['name'] in ('EyeTargetL','EyeTargetR') else anchor_name
     target=unique(sn,name);newworld=mat(target)
    elif kind=='body':
     target=sn.get(path)
     while target is not None and target['path'] not in standard_body_bones:target=sn.get(target['parent'])
     if target is None:target=min((sn[p] for p in standard_body_bones if p in sn),key=lambda candidate:np.linalg.norm(mat(candidate)[:3,3]-oldworld[:3,3]))
     name,newworld=target['name'],mat(target)
    elif old['name'].startswith('PMX2KK '):name,newworld=newframe(path)
    elif kind=='hair':name,newworld=anchor_name,mat(anchor)
    else:name,newworld=old['name'],mat(sn[path])
   newbind=np.linalg.inv(newworld)@oldworld@oldbind
   source_skins.append(oldworld@oldbind);target_worlds.append(newworld)
   struct.pack_into('<16f',data,bind_offset+i*64,*newbind.flatten(order='F'))
   bones.append(name)
  if kind in ('face','hair','outfit'):
   # Author a conventional rest-space skin instead of serializing the runtime's
   # mixed-coordinate, per-bone compensation matrices.
   skin=np.sum(np.asarray(source_skins)[vertex['ids']]*vertex['weights'][:,:,None,None],axis=1)
   points=np.einsum('nij,nj->ni',skin,np.c_[vertex['v'][:,:3],np.ones(nv)])[:,:3]
   normals=np.einsum('nij,nj->ni',np.linalg.inv(skin[:,:3,:3]).transpose(0,2,1),vertex['v'][:,3:6])
   normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-10)
   vertex['v'][:,:3]=points;vertex['v'][:,3:6]=normals
   if kind=='face':
    np.save(out/'face-linear.npy',skin[:,:3,:3])
    # Flat PMX iris surfaces must not inherit the full rotation of a native
    # eyeball pivot situated behind them. Bound the displacement by the measured
    # iris width; blend the remainder to the stable face anchor. Neutral geometry
    # is unchanged because all three bones now use conventional rest binds.
    root_index=bones.index(anchor_name);gaze=[]
    for eye_index,name in enumerate(bones):
     if name not in ('EyeTargetL','EyeTargetR'):continue
     selected=np.any((vertex['ids']==eye_index)&(vertex['weights']>.1),axis=1)
     if not selected.any():continue
     points_eye=points[selected];width=float(np.ptp(points_eye[:,0]))
     lever=float(np.linalg.norm(np.median(points_eye,axis=0)-target_worlds[eye_index][:3,3]))
     gain=min(1.,max(.05,.30*width/max(lever,1e-6)))
     for vi in np.flatnonzero(selected):
      row={}
      for idx,weight in zip(vertex['ids'][vi],vertex['weights'][vi]):
       if weight<=0:continue
       if idx==eye_index:
        row[root_index]=row.get(root_index,0)+float(weight)*(1-gain);weight=float(weight)*gain
       row[int(idx)]=row.get(int(idx),0)+float(weight)
      ordered=sorted(row.items(),key=lambda x:-x[1]);assert len(ordered)<=4
      vertex['ids'][vi]=0;vertex['weights'][vi]=0
      for slot,(idx,weight) in enumerate(ordered):vertex['ids'][vi,slot]=idx;vertex['weights'][vi,slot]=weight
     gaze.append(dict(bone=name,iris_width=width,pivot_distance=lever,native_rotation_weight=gain))
    (out/'gaze-fit.json').write_text(json.dumps(gaze,indent=2))
   for i,world in enumerate(target_worlds):struct.pack_into('<16f',data,bind_offset+i*64,*np.linalg.inv(world).flatten(order='F'))
  # Serialized meshes must not retain unused template bone slots or duplicate
  # runtime aliases. Keep the palette and its indices consistent on disk.
  compact=[];compact_binds=[];remap={};seen={}
  for i in sorted(used):
   values=struct.unpack_from('<16f',data,bind_offset+i*64)
   signature=(bones[i],tuple(round(x,6) for x in values))
   if signature not in seen:seen[signature]=len(compact);compact.append(bones[i]);compact_binds.append(values)
   remap[i]=seen[signature]
  ids=vertex['ids'].copy()
  for j in range(4):vertex['ids'][:,j]=np.array([remap.get(int(i),0) for i in ids[:,j]])
  data=bytearray(data[:bind_offset])+bytearray(b''.join(struct.pack('<16f',*v) for v in compact_binds))+data[bind_offset+nb*64:]
  struct.pack_into('<i',data,12,len(compact));bones=compact
  # Include complete descendants so native DynamicBone has chain end points.
  for chain in ref['chains']:
   root=chain['root'];wrapper=chain['path']
   if root not in allframes:continue
   for path in rn:
    if path.startswith(root+'/'):newframe(path)
   limits=[bend_limits.get(rn[p]['name'].replace('PMX2KK dynamic ',''),-1) for p in allframes if p==root or p.startswith(root+'/')]
   limits=[v for v in limits if v>=0]
   # Native DynamicBone's stiffness limits displacement to 2*L*(1-s).
   # Translate the source angle envelope to a conservative chord-distance
   # envelope. This is an approximation, not the original custom constraint.
   angle=max(limits) if limits else np.pi/3
   stiffness=max(float(chain['stiffness']),1-np.sin(min(angle,np.pi/3)/2))
   native=dict(chain,node=allframes[wrapper]['name'],root=allframes[root]['name'])
   native.update(stiffness=float(stiffness),damping=max(.45,float(chain['damping'])),source_bend_limit_radians=float(angle))
   chains.append(native)
  target=out/(kind+'.bin');target.write_bytes(data)
  if kind=='body':
   from .body_attributes import from_game,write as write_aux
   write_aux(str(target)+'.aux',from_game(game,vertex),nv)
  textures=[]
  # Original PNGs already contain the authored material color/opacity. Do not
  # take head albedo through GPU readback, HSV gradients or body color matching.
  original_textures=[m['path'] for m in head_source['materials']] if kind=='face' else None
  if original_textures is not None and len(original_textures)!=ns:raise ValueError('Source head material count changed')
  for i,t in enumerate(original_textures if original_textures is not None else source['textures']):
   if t:shutil.copy2(Path(t) if original_textures is not None else REF/t,out/(kind+'-tex-'+str(i)+'.png'));textures.append(str(out/(kind+'-tex-'+str(i)+'.png')))
   else:textures.append('')
  manifest.append(dict(kind=kind,file=str(target),bones=bones,frames=list(allframes.values()),chains=chains,implants=implants,textures=textures,vertices=nv,shapes=nsh))
 from .seam import bake
 seam=bake(B,manifest,ref,std,runtime_config['body'],REF,runtime_config.get('skinColor',{}).get('slots',[1]))
 face_item=next(i for i in manifest if i['kind']=='face')
 from . import mesh_payload as mp
 eye_path=Path(source_head_path).parent/'source-eye-frames.npz'
 if not eye_path.is_file():raise ValueError('缺少渐进式闭眼修正数据，请重新导出当前场景')
 payload=mp.read(face_item['file']);linear=np.load(out/'face-linear.npy');payload['frames']={}
 with np.load(eye_path) as f:
  for i,(name,_,_) in enumerate(payload['shapes']):
   if 'weights_'+str(i) in f:
    payload['frames'][name]=[(float(w),np.einsum('nij,nj->ni',linear,d)) for w,d in zip(f['weights_'+str(i)],f['deltas_'+str(i)])]
 mp.write(face_item['file'],payload)
 if face_item['vertices']!=head_source['vertices']:raise ValueError('Reference snapshot added or removed source-head vertices')
 (out/'assets.json').write_text(json.dumps(dict(key=key,bundle=str(bundle),items=manifest,seam=seam),ensure_ascii=False,indent=2),encoding='utf8')
 return dict(key=key,bundle=str(bundle),items=manifest,seam=seam)
