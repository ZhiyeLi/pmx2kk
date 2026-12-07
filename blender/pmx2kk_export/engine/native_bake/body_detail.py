"""Transfer the accepted SAC surface onto this game's measured, fitted body.

Retain stock vertex indices so neck joins remain exact in KK and KKS. The
template contains authored geometry only; every character's deformation is
measured afresh. No live BP component or additional bone hierarchy is required.
"""
import hashlib,json
from pathlib import Path
import numpy as np
from . import mesh_payload as mp

def nearest(q,values,k=1):
    ids=[];ds=[]
    for start in range(0,len(q),96):
        distance=np.sum((q[start:start+96,None]-values[None])**2,axis=2)
        ix=np.argpartition(distance,k-1,axis=1)[:,:k]
        ids.append(ix);ds.append(np.take_along_axis(distance,ix,axis=1))
    return np.concatenate(ids),np.concatenate(ds)

def match_shared_vertices(points,source,uv,source_uv,channels=(),tolerance=2e-6):
    """Match shader seams without collapsing coincident native vertex copies.

    Position and primary UV do not identify a KK vertex: the breast overlay,
    for example, splits UV1 while keeping both of those values identical.
    Restrict correspondence to the same surface point and primary UV first,
    then use the remaining shader UVs to select the correct side of the seam.
    Normals/tangents are deliberately excluded: the detail author edited them.
    """
    points=np.asarray(points);source=np.asarray(source);uv=np.asarray(uv);source_uv=np.asarray(source_uv)
    matched=[];shared=[];ambiguous=0;resolved=0
    for start in range(0,len(points),96):
        distance=np.sum((points[start:start+96,None]-source[None])**2,axis=2)
        same=distance<tolerance*tolerance;exact=same.any(1)
        choice=distance.argmin(1)
        for row in np.flatnonzero(exact):
            ids=np.flatnonzero(same[row]);i=start+row
            primary=np.sum((source_uv[ids]-uv[i])**2,axis=1)
            ids=ids[primary<=primary.min()+1e-14]
            if len(ids)>1:
                ambiguous+=1;score=np.zeros(len(ids))
                for authored,native in channels:
                    if len(authored) and len(native):
                        score+=np.sum((native[ids]-authored[i])**2,axis=1)
                selected=int(score.argmin());resolved+=int(np.ptp(score)>1e-12)
                choice[row]=ids[selected]
            else:choice[row]=ids[0]
        matched.append(choice);shared.append(exact)
    return np.concatenate(matched),np.concatenate(shared),dict(
        method='position_then_primary_uv_then_shader_uvs',
        ambiguous_primary_uv_vertices=ambiguous,shader_uv_disambiguated_vertices=resolved)

def local_field(point,source,target,ids,d2,evidence=None):
    local=source[ids]-point;scale=max(np.sqrt(d2.max()),1e-5)
    weight=np.exp(-d2/max(np.median(d2),1e-10));field=target[ids]-source[ids]
    center=np.average(local,axis=0,weights=weight);offset=np.average(field,axis=0,weights=weight)
    x=(local-center)*np.sqrt(weight[:,None]);y=(field-offset)*np.sqrt(weight[:,None])
    # A surface patch usually constrains two directions well. Its tiny normal
    # variation must not decide an arbitrary compression or flip. Estimate a
    # proper local similarity from the measured correspondences, then smoothly
    # admit affine corrections only along sufficiently sampled directions.
    a,values,b=np.linalg.svd(x.T@(x+y));orientation=np.ones(3)
    orientation[-1]=1. if np.linalg.det(a@b)>=0 else -1.;rotation=(a*orientation)@b
    energy=np.sum(x*x)
    if energy<=1e-16:raise ValueError('身体细节邻域缺少有效空间分布')
    similarity=np.sum(values*orientation)/energy
    prior=scale*(similarity*rotation-np.eye(3))
    x=x/scale
    u,s,v=np.linalg.svd(x,full_matrices=False)
    confidence=np.clip((s/s[0]-.035)/(.1-.035),0.,1.)
    confidence=confidence*confidence*(3.-2.*confidence)
    inverse=np.divide(confidence,s,out=np.zeros_like(s),where=s>1e-12)
    coef=prior+(v.T*inverse)@u.T@(y-x@prior)
    jac=np.eye(3)+coef.T/scale;singular=np.linalg.svd(jac,compute_uv=False)
    if not np.isfinite(jac).all() or singular.min()<.25 or singular.max()>3 or np.linalg.det(jac)<=0:
        raise ValueError('身体细节适配产生不可靠的局部缩放（范围 %.4g–%.4g，邻域条件比 %.4g），请保留诊断目录'%(singular.min(),singular.max(),s[-1]/s[0]))
    if evidence is not None:
        evidence.update(support_ratio=float(s[-1]/s[0]),regularized=bool(confidence[-1]<1),minimum_scale=float(singular.min()),maximum_scale=float(singular.max()))
    return point+offset-center@coef/scale,jac

def transfer(body,names,game):
    import UnityPy
    from UnityPy.helpers.MeshHelper import MeshHandler
    folder=Path(__file__).with_name('templates');meta=json.loads((folder/'sac_roastie2.json').read_text(encoding='utf8'))
    path=folder/'sac_roastie2.npz'
    if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['template_sha256']:raise ValueError('身体细节模板损坏，请重新安装插件')
    with np.load(path,allow_pickle=False) as data:d={k:data[k].copy() for k in data.files}
    env=UnityPy.load(str(Path(game)/'abdata/chara/oo_base.unity3d'));matches=[]
    for obj in env.objects:
        if obj.type.name!='SkinnedMeshRenderer' or obj.read().m_GameObject.read().m_Name!='o_body_a':continue
        r=obj.read();mesh=r.m_Mesh.deref()
        if mesh.read().m_VertexData.m_VertexCount!=len(body['vertices']):continue
        h=MeshHandler(mesh.read());h.process()
        if np.allclose(h.m_UV0,body['vertices']['v'][:,6:8],atol=1e-7,rtol=0):matches.append((r,mesh.read_typetree(),h))
    if len(matches)!=1:raise ValueError('无法将身体细节匹配到当前 KK/KKS 的原生顶点顺序')
    r,t,h=matches[0];source=np.array(h.m_Vertices);snames=[b.read().m_GameObject.read().m_Name for b in r.m_Bones]
    binds=np.array([[[b[f'e{i}{j}'] for j in range(4)] for i in range(4)] for b in t['m_BindPose']])
    transforms=np.array([np.linalg.inv(binds[snames.index(n)])@b for n,b in zip(d['names'],d['binds'])]);initial=np.median(transforms,axis=0)
    points=d['vertices'];aligned=(np.c_[points,np.ones(len(points))]@initial.T)[:,:3]
    ix,dist=nearest(aligned,source);good=dist[:,0]<1e-8
    if good.sum()<len(source)*.9:raise ValueError('当前身体不适用已验收的细节模板，拒绝猜测位置')
    a=points[good];b=source[ix[good,0]];ac=a.mean(0);bc=b.mean(0);u,_,vt=np.linalg.svd((a-ac).T@(b-bc));rotation=u@vt
    if np.linalg.det(rotation)<0:raise ValueError('身体细节匹配发生镜像反转')
    aligned=(points-ac)@rotation+bc
    matched,exact,correspondence=match_shared_vertices(aligned,source,d['uv'],np.asarray(h.m_UV0),
        [(d[name],np.asarray(getattr(h,field))) for name,field in [('uv1','m_UV1'),('uv2','m_UV2')]])
    if exact.sum()<len(source)*.95:raise ValueError('身体细节与原生表面的共有顶点不足')
    novel=np.flatnonzero(~exact);neighbor,d2=nearest(aligned[novel],source,48)
    extra=np.zeros(len(novel),dtype=mp.VERTEX);extra['v'][:,6:8]=d['uv'][novel]
    target=body['vertices']['v'][:,:3];fit_rows=[]
    for row,vid in enumerate(novel):
        fit={}
        try:position,jac=local_field(aligned[vid],source,target,neighbor[row],d2[row],fit)
        except ValueError as exc:raise ValueError('身体细节模板顶点 %d：%s'%(vid,exc)) from exc
        fit_rows.append(fit);extra['v'][row,:3]=position
        normal=np.linalg.solve(jac.T,d['normals'][vid]@rotation);extra['v'][row,3:6]=normal/np.linalg.norm(normal)
        extra['ids'][row]=[names.index(d['names'][i]) for i in d['ids'][vid]];extra['weights'][row]=d['weights'][vid]
    mapping=matched.copy();mapping[novel]=np.arange(len(novel))+len(target)
    def key(p):return tuple(sorted(tuple(x) for x in np.round(p,5)))
    kept={tuple(sorted(row)) for row in body['triangles'][0].reshape(-1,3)}
    native_tri=np.frombuffer(bytes(t['m_IndexBuffer']),dtype='<u4' if t.get('m_IndexFormat',0) else '<u2').reshape(-1,3)
    removed={key(source[row]) for row in native_tri if tuple(sorted(row)) not in kept}
    keep=np.array([key(aligned[row]) not in removed for row in d['triangles']])
    if np.count_nonzero(~keep)!=len(removed):raise ValueError('身体细节替换无法保留已计算的完整颈部边界')
    result=dict(vertices=np.concatenate([body['vertices'],extra]),binds=body['binds'],triangles=[mapping[d['triangles'][keep]].ravel()],shapes=[],aux={})
    for name,original in body['aux'].items():
        if len(original):
            if len(d[name])!=len(points):raise ValueError('身体细节模板缺少着色器通道：'+name)
            result['aux'][name]=np.concatenate([original,d[name][novel]])
        else:result['aux'][name]=original
    fit_proof=dict(method='conditioned_local_affine_with_similarity_prior',regularized_points=sum(r['regularized'] for r in fit_rows),minimum_scale=min(r['minimum_scale'] for r in fit_rows),maximum_scale=max(r['maximum_scale'] for r in fit_rows))
    return result,dict(template_guid=meta['guid'],template_sha256=meta['template_sha256'],base_vertices=len(target),detail_vertices=len(novel),shared_vertices=int(exact.sum()),vertices=len(result['vertices']),triangles=int(keep.sum()),original_vertex_indices_retained=True,original_vertices_unchanged=True,native_bones_only=True,custom_runtime_required=False,local_fit=fit_proof,vertex_correspondence=correspondence)
