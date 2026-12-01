"""Semantic, multi-view facial parameter fitting from the current PMX geometry."""
import json, struct
from pathlib import Path
import numpy as np
from core import read_json, write_json


def measure_target(parts,recipe,head,job):
    from head import coords,skin_vertices
    meshes=[]
    for key,obj in parts.items():
        if recipe['materials'][key] not in ['FACE','IRIS','FACE_DETAIL']:continue
        material=next(m for m in read_json(job/'inspect.json')['materials'] if m['id']==key)
        points=[head['linear']@v+head['offset'] for v in coords(obj)]
        meshes.append(dict(id=key,name=material['name'],role=('IRIS' if key in head['report']['iris_materials'] else 'FACE_DETAIL' if recipe['materials'][key]=='IRIS' else recipe['materials'][key]),
                           vertices=[[-v.x,v.z,-v.y] for v in points],
                           texture=material.get('texture',''),iris_layer=obj in head['iris_layers'],
                           polygon_uvs=[[list(obj.data.uv_layers.active.data[i].uv) for i in poly.loop_indices] for poly in obj.data.polygons],
                           polygons=[list(p.vertices) for p in obj.data.polygons],
                           skin_indices=sorted(skin_vertices(obj)) if recipe['materials'][key]=='FACE' else []))
    target=dict(source_sha256=recipe['identity']['source_sha256'],space='unity head-local',
                normalization=head['report'],meshes=meshes)
    write_json(job/'face-target.json',target)
    return target


def read_meshes(path):
    with open(path,'rb') as f:
        integer=lambda:struct.unpack('<i',f.read(4))[0]
        if integer()!=20261127:raise ValueError('Unexpected runtime mesh dump')
        count=integer();meshes={}
        for _ in range(count):
            length=0
            for shift in range(0,35,7):
                b=f.read(1)[0];length|=(b&127)<<shift
                if b<128:break
            name=f.read(length).decode('utf-8');nv=integer();nt=integer()
            meshes[name]=dict(vertices=np.frombuffer(f.read(nv*12),dtype='<f4').reshape(-1,3).copy(),
                              triangles=np.frombuffer(f.read(nt*4),dtype='<i4').reshape(-1,3).copy())
        if f.read():raise ValueError('Unexpected mesh dump tail')
    return meshes


def boundary_components(vertices,polygons):
    # Merge exact UV seams before counting open surface edges.
    _,unique=np.unique(np.round(vertices,6),axis=0,return_inverse=True)
    edges={};members={}
    for i,g in enumerate(unique):members.setdefault(int(g),[]).append(i)
    for poly in polygons:
        q=[int(unique[i]) for i in poly]
        for a,b in zip(q,q[1:]+q[:1]):
            if a==b:continue
            k=tuple(sorted((a,b)));edges[k]=edges.get(k,0)+1
    adjacent={}
    for (a,b),count in edges.items():
        if count==1:adjacent.setdefault(a,set()).add(b);adjacent.setdefault(b,set()).add(a)
    seen=set();components=[]
    for start in adjacent:
        if start in seen:continue
        stack=[start];seen.add(start);ids=[]
        while stack:
            i=stack.pop();ids+=members[i]
            for n in adjacent[i]-seen:seen.add(n);stack.append(n)
        if len(ids)>=4:components.append(np.array(sorted(set(ids)),dtype=int))
    return components


def _subset(points,count):
    return np.arange(len(points)) if len(points)<=count else np.linspace(0,len(points)-1,count,dtype=int)


def _nearest(query,points,axes=(1,1,1)):
    scale=np.asarray(axes);indices=[]
    for block in np.array_split(query,max(1,int(np.ceil(len(query)/100)))):
        d=((block[:,None,:]-points[None,:,:])*scale)**2
        indices.extend(np.argmin(d.sum(2),axis=1))
    return np.asarray(indices,dtype=int)


def load_response(directory):
    directory=Path(directory);cache=directory/'response.npz'
    names=['cf_O_face','cf_O_eyeline','cf_Ohitomi_L','cf_Ohitomi_R','cf_O_mayuge']
    if cache.is_file():
        with np.load(cache) as data:return {n:dict(base=data[n+'_base'],delta=data[n+'_delta'],triangles=data[n+'_tri']) for n in names}
    if not (directory/'complete.txt').exists():raise ValueError('Face response calibration incomplete')
    base=read_meshes(directory/'base.bin');samples=[]
    for kind,count,step in [('native',52,.3),('extra',12,1.)]:
        for i in range(count):
            lo=read_meshes(directory/f'{kind}-{i}-0.bin');hi=read_meshes(directory/f'{kind}-{i}-1.bin')
            samples.append({n:(hi[n]['vertices']-lo[n]['vertices'])/(2*step) for n in names})
    result={n:dict(base=base[n]['vertices'],triangles=base[n]['triangles'],delta=np.stack([d[n] for d in samples],axis=-1)) for n in names}
    np.savez_compressed(cache,**{n+'_'+k:v for n,m in result.items() for k,v in [('base',m['base']),('delta',m['delta']),('tri',m['triangles'])]})
    return result



def aperture_curve(vertices,triangles,iris):
    """Intersect facial skin with the fitted eye surface; excludes hidden liner strips."""
    center=(iris.max(0)+iris.min(0))/2
    def design(v):
        x=(v[:,0]-center[0])/.03;y=(v[:,1]-center[1])/.03
        return np.column_stack([np.ones(len(v)),x,y,x*x,x*y,y*y])
    coefficients=np.linalg.lstsq(design(iris),iris[:,2],rcond=None)[0]
    depth=vertices[:,2]-design(vertices)@coefficients
    edges=np.unique(np.sort(np.concatenate([triangles[:,[0,1]],triangles[:,[1,2]],triangles[:,[2,0]]]),axis=1),axis=0)
    a,b=edges[:,0],edges[:,1]
    cross=(depth[a]*depth[b]<=0)&(np.abs(depth[a]-depth[b])>1e-8)
    a,b=a[cross],b[cross];t=depth[a]/(depth[a]-depth[b]);points=vertices[a]*(1-t[:,None])+vertices[b]*t[:,None]
    keep=(abs(points[:,0]-center[0])<.04)&(abs(points[:,1]-center[1])<.037)&(points[:,2]>.045)
    return a[keep],b[keep],t[keep],points[keep]


def triangles(polygons):
    return np.array([[p[0],p[i],p[i+1]] for p in polygons for i in range(1,len(p)-1)],dtype=int)

def groups_for_target(target,response):
    face=next(m for m in target['meshes'] if m['role']=='FACE');v=np.array(face['vertices']);skin=v[np.array(face['skin_indices'])]
    iris=np.concatenate([np.array(m['vertices']) for m in target['meshes'] if m['role']=='IRIS'])
    eye_y=np.mean([np.mean(iris[iris[:,0]*side>0],axis=0)[1] for side in [-1,1]])
    native=response['cf_O_face']['base'];groups=[]
    # Visible frontal facial surface. Hair-covered scalp, neck and separate ears
    # do not dictate eye or jaw width.
    target_front=skin[(skin[:,1]>-.032)&(skin[:,1]<eye_y+.052)&(np.abs(skin[:,0])<.1)&(skin[:,2]>.035)]
    ids=np.where((native[:,1]>-.032)&(native[:,1]<eye_y+.052)&(np.abs(native[:,0])<.1)&(native[:,2]>.035))[0]
    groups.append(dict(name='skin',mesh='cf_O_face',ids=ids[_subset(ids,400)],target=target_front,weight=1.,axes=[1.,1.,1.],reverse=False))
    loops=boundary_components(v,face['polygons'])
    for side,label in [(-1,'L'),(1,'R')]:
        ip=iris[iris[:,0]*side>0];eye_center=(ip.max(0)+ip.min(0))/2
        # Iris position is constrained independently of its textured silhouette.
        # The source texture is reprojected after fitting; raw iris mesh bounds
        # are not the rendered pupil boundary in KK.
        name='cf_Ohitomi_'+label;nv=response[name]['base'];center_ids=np.arange(len(nv))
        groups.append(dict(name='iris_center_'+label,mesh=name,ids=center_ids,target=eye_center[None,:],weight=3.,axes=[1,1,.5],center=True))
        eligible=[ix for ix in loops if len(ix)>=8 and np.mean(v[ix,0])*side>0 and abs(np.mean(v[ix,1])-eye_center[1])<.025 and np.ptp(v[ix,0])>.02 and np.ptp(v[ix,1])>.008]
        if eligible:
            ring=v[min(eligible,key=lambda ix:np.linalg.norm(v[ix].mean(0)-eye_center))]
            evidence='skin opening boundary'
        else:
            _,_,_,ring=aperture_curve(v,triangles(face['polygons']),ip)
            evidence='skin/eye surface intersection'
            if len(ring)<6:
                eye=next(m for m in target['meshes'] if m['role']=='IRIS')
                iv=np.array(eye['vertices']);outline=boundary_components(iv,eye['polygons'])
                ring=np.concatenate([iv[ix] for ix in outline]) if outline else ip
                ring=ring[ring[:,0]*side>0];evidence='iris envelope fallback; manual review required'
        groups.append(dict(name='eye_aperture_'+label,mesh='cf_O_face',ids=np.arange(len(native)),target=ring,
                           weight=8.,axes=[1,1,.4],visible_eye=name,evidence=evidence))
    lips=[ix for ix in loops if abs(v[ix,0].mean())<.01 and -.015<v[ix,1].mean()<eye_y*.55 and np.ptp(v[ix,0])>.01 and np.ptp(v[ix,1])<.025]
    if lips:
        ring=v[min(lips,key=lambda ix:abs(v[ix,1].mean()-.008))];center=ring.mean(0)
        ids=np.where((abs(native[:,0])<.032)&(abs(native[:,1]-center[1])<.009)&(native[:,2]>.08))[0]
        if len(ids)>5:groups.append(dict(name='mouth',mesh='cf_O_face',ids=ids,target=ring,weight=2.,axes=[1,1,.6],reverse=True))
    brows=[np.array(m['vertices']) for m in target['meshes'] if any(k in m['name'].lower() for k in ['眉','brow'])]
    if brows:groups.append(dict(name='brows',mesh='cf_O_mayuge',ids=np.arange(len(response['cf_O_mayuge']['base'])),target=np.concatenate(brows),weight=.4,axes=[1,1,.3],reverse=False))
    if len(groups)<5:raise ValueError('Reliable eye/face landmarks could not be measured; confirm FACE/IRIS material roles')
    return groups


def _system(groups,response,x,parameters):
    aa=[];bb=[];errors={}
    for g in groups:
        model=response[g['mesh']];ids=g['ids'];base=model['base'][ids];delta=model['delta'][ids,:,:parameters]
        predicted=base+delta@x
        target=g['target'];axes=np.asarray(g['axes'])
        if g.get('visible_eye'):
            eye=response[g['visible_eye']];iris=eye['base']+eye['delta'][:,:,:parameters]@x
            a,b,t,curve=aperture_curve(predicted,model['triangles'],iris)
            if len(curve)<6:raise ValueError('Native visible eye contour could not be measured')
            selected=_nearest(target,curve,axes);a,b,t=a[selected],b[selected],t[selected]
            base=base[a]*(1-t[:,None])+base[b]*t[:,None]
            delta=delta[a]*(1-t[:,None,None])+delta[b]*t[:,None,None]
            predicted=curve[selected];desired=target
        elif g.get('center'):
            base=base.mean(0,keepdims=True);delta=delta.mean(0,keepdims=True);predicted=predicted.mean(0,keepdims=True);desired=target
        elif g.get('reverse'):
            # Sample the target curve; retain the nearest native curve point as
            # a correspondence for this iteration. Do not shrink an entire line
            # strip to the opening, which would collapse eyelash thickness.
            selected=_nearest(target,predicted,axes);base=base[selected];delta=delta[selected];predicted=predicted[selected];desired=target
        else:
            desired=target[_nearest(predicted,target,axes)]
        difference=(predicted-desired)*axes
        distances=np.linalg.norm(difference,axis=1)
        errors[g['name']]=float(np.sqrt(np.mean(np.sum(difference*difference,axis=1))))
        robust=np.sqrt(np.minimum(1.,.01/np.maximum(distances,1e-8)))
        weights=np.sqrt(g['weight']/len(base))*robust[:,None]*axes
        aa.append((delta*weights[:,:,None]).reshape(-1,parameters));bb.append(((desired-base)*weights).ravel())
    return np.concatenate(aa),np.concatenate(bb),errors


def _bounded_quadratic(a,b,low,high,penalty,initial):
    h=a.T@a+np.diag(penalty**2);g=a.T@b;x=initial.copy()
    for iteration in range(200):
        previous=x.copy()
        for i in range(len(x)):
            x[i]=np.clip(x[i]+(g[i]-h[i]@x)/max(h[i,i],1e-12),low[i],high[i])
        if np.max(abs(x-previous))<1e-6:break
    return x


def fit_parameters(target,response,mode='ABMX'):
    count=52 if mode=='NATIVE' else 64
    groups=groups_for_target(target,response);x=np.zeros(count);history=[]
    low=np.r_[np.full(52,-.5),np.full(count-52,-1.5)];high=np.r_[np.full(52,.5),np.full(count-52,2.5)]
    penalty=np.r_[np.full(52,.00045),np.full(count-52,.0009)]
    _,_,before=_system(groups,response,x,count)
    for iteration in range(18):
        a,b,error=_system(groups,response,x,count);new=_bounded_quadratic(a,b,low,high,penalty,x)
        history.append(dict(iteration=iteration,groups=error))
        change=np.max(abs(new-x));x=new
        if change<1e-5:break
    _,_,after=_system(groups,response,x,count)
    return dict(schema=1,source_sha256=target['source_sha256'],mode=mode,face=(.5+x[:52]).tolist(),
                extra=x[52:].tolist() if count>52 else [0.]*12,
                before_rmse=before,predicted_rmse=after,history=history,landmark_evidence={g['name']:g.get('evidence','source geometry') for g in groups},
                saturated_controls=np.where((abs(x-low)<1e-4)|(abs(x-high)<1e-4))[0].tolist(),
                method='semantic robust ICP / bounded response-field least squares',
                game_verified=False)


def extra_modifiers(solution,control_path):
    result={}
    for value,line in zip(solution['extra'],Path(control_path).read_text(encoding='utf-8-sig').splitlines()):
        name,kind,axis,step,bones=line.split('|');axis=int(axis);step=float(step)
        if abs(value)<1e-8:continue
        for bone in bones.split(','):
            row=result.setdefault(bone,dict(bone=bone))
            row.setdefault(kind,[1.,1.,1.] if kind=='scale' else [0.,0.,0.])[axis]=(1 if kind=='scale' else 0)+float(value)*step
    return list(result.values())


def implementation_signature(mode):
    """Invalidate old solutions when their actual geometry/solver implementation changes."""
    import hashlib
    root=Path(__file__).parent
    names=['facefit.py','face_rig.py','eye_features.py','eye_refine.py']
    if mode=='SOURCE':names=['core.py','worker.py','head.py','convert.py','texture_alpha.py','assets.py','preflight.py','source_semantics.py','proportions.py','auto_fit.py','source_shell.py','source_head.py','source_shapes.py','skin_weights.py','backend/SourceMorphWriter.cs','source_morphs.py','source_bone_morphs.py','source_tongue.py','source_mouth.py','body_model.py','body_response.py','body_fit.py','body_hand.py','body_height.py','body_motion.py','rig_math.py','body_sections.py','body_neck.py','body_foot.py','body_follow.py','body_seam.py','source_physics.py','runtime_config.py','runtime/Integration35.cs','runtime/NativeMotion39.cs','runtime/AbmxCompatibility50.cs','runtime/ContactSkin41.cs','runtime/ClothCoupling41.cs','runtime/RuntimeCompatibility41.cs','runtime/SeamColor35.cs','runtime/PhysicsContact35.cs','runtime/CollisionShape42.cs','runtime/CollarMorph35.cs','fit_review.py','source_occlusion.py','source_skin.py','runtime/SourceHeadBridge.cs','runtime/build.ps1','backend/build.ps1','data/kk-source-head-interface.json','backend/source_head.ps1','facefit.py']
    h=hashlib.sha256()
    for name in names:h.update(name.encode());h.update((root/name).read_bytes())
    return h.hexdigest()


def recipe_signature(recipe):
    import hashlib,json
    data={k:recipe.get(k) for k in ['materials','bone_overrides']}
    data['settings']={k:v for k,v in recipe['settings'].items() if k not in ['abmx_profile']}
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode('utf8')).hexdigest()


def fit_job(recipe,job):
    mode=recipe['settings'].get('face_mode','OFF')
    if mode=='OFF':return None
    if mode=='SOURCE':return load_solution(recipe,job)
    from auto_fit import environment
    env,path=environment(recipe);target=read_json(job/'face-target.json')
    from face_rig import FaceRig,fit_nonlinear
    rig=FaceRig(env['face_rig'],env['face_controls'])
    rig.load_blink(env['face_blink'])
    rig.adapt_face(read_json(job/'face-authored-basis.json'),read_json(env['face_reference_basis']))
    result=fit_nonlinear(target,rig,mode)
    if recipe['settings'].get('eye_refine',False):
        from eye_refine import refine
        from eye_features import project_job
        if not env.get('eye_calibration'):raise ValueError('Eye refinement requires native UV/alpha calibration')
        result=refine(target,rig,result,env['eye_calibration'])
        x=np.r_[np.array(result['face'])-.5,result['extra']]
        result['eye_detail_files']=project_job(target,rig,x,env['eye_calibration'],job)
        result['predicted_rmse_before_eye_refinement']=result['predicted_rmse']
        groups=groups_for_target(target,rig.response(np.zeros(64),False))
        _,_,result['predicted_rmse']=_system(groups,rig.response(x,False),np.zeros(64),64)
    result['abmx_modifiers']=extra_modifiers(result,env['face_controls'])
    from core import fingerprint
    result['implementation_sha256']=implementation_signature(mode);result['recipe_sha256']=recipe_signature(recipe);result['environment']=str(path);result['target_sha256']=fingerprint(job/'face-target.json');write_json(job/'auto-face.json',result)
    return result


def load_solution(recipe,job):
    if recipe['settings'].get('face_mode','OFF')=='OFF':return None
    from core import fingerprint
    result=read_json(job/'auto-face.json')
    if result['source_sha256']!=recipe['identity']['source_sha256'] or result['target_sha256']!=fingerprint(job/'face-target.json'):
        raise ValueError('Face measurements changed; rebuild the current PMX')
    if result['mode']!=recipe['settings']['face_mode']:raise ValueError('Face fitting mode changed; rebuild')
    if result.get('implementation_sha256')!=implementation_signature(result['mode']):raise ValueError('Face implementation changed or legacy cached solution; rebuild')
    if result.get('recipe_sha256')!=recipe_signature(recipe):raise ValueError('Face recipe changed; rebuild measurements')
    values=np.asarray(result['face'])
    if values.shape!=(52,) or not np.all(np.isfinite(values)) or np.any(values<0) or np.any(values>1):
        raise ValueError('Invalid native face parameter result')
    return result

