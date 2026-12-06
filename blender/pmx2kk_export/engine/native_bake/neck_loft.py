"""Smooth only the generated body-owned connection, preserving both boundaries."""
import copy
import numpy as np
from . import mesh_payload as mp
from .body_bridge import parameters,row,mix
from .body_color import sample,linear,srgb,gradient
from .neck_surface import unit,interpolate_normals,cylindrical_loft,zipper,EdgeColors,ring_parameters


def build(body,worlds,names,face,p,source_colors,slopes,body_image,surface_textures=()):
    body=p.get('body',body)
    points=p['points'];lower=p['lower'];top=p['top'];anchors=p['anchors'];caps=p['cap_ids']
    lp,lmethod=ring_parameters(points[lower],points[lower].mean(0));tp,tmethod=ring_parameters(top,top.mean(0))
    if lmethod!=tmethod:lp=parameters(points[lower]);tp=parameters(top);lmethod=tmethod='ordered arc fallback'
    phase=0.
    if lmethod=='azimuth':
        low_start=points[lower[0]]-points[lower].mean(0);top_start=top[0]-top.mean(0)
        phase=float(np.angle(np.exp(1j*(np.arctan2(top_start[2],top_start[0])-np.arctan2(low_start[2],low_start[0]))))/(2*np.pi))
    lower_parameters=(lp[:-1]-phase)%1
    head_id=names.index('cf_s_head')
    skin=np.asarray(worlds)@body['binds'];vertex_skin=mp.skin(body,worlds)
    world_normal=lambda i:unit(np.linalg.inv(vertex_skin[i,:3,:3]).T@body['vertices']['v'][i,3:6])
    lower_normals=np.array([world_normal(i) for i in lower])
    top_normals=np.array([unit(face['vertices']['v'][i,3:6]) if i>=0 else world_normal(c) for i,c in zip(anchors,caps)])
    def lookup(params,s):
        k=int(np.clip(np.searchsorted(params,s,side='right')-1,0,len(params)-2))
        return k,(s-params[k])/max(params[k+1]-params[k],1e-12)
    def endpoints(s):
        a,u=lookup(lp,(s+phase)%1);b,v=lookup(tp,s);aa=(a+1)%len(lower);bb=(b+1)%len(top)
        low=points[lower[a]]*(1-u)+points[lower[aa]]*u;high=top[b]*(1-v)+top[bb]*v
        ln=unit(lower_normals[a]*(1-u)+lower_normals[aa]*u);hn=unit(top_normals[b]*(1-v)+top_normals[bb]*v)
        lw=mix(row(body['vertices'][lower[a]]),row(body['vertices'][lower[aa]]),u)
        high_weight=lambda k:{head_id:1.} if anchors[k]>=0 else row(body['vertices'][caps[k]])
        hw=mix(high_weight(b),high_weight(bb),v)
        return low,high,ln,hn,lw,hw
    params=np.unique(np.round(np.r_[lower_parameters,tp,np.linspace(0,1,max(64,len(lower),len(top))+1)],12))
    ends=[endpoints(s) for s in params];a,b,na,nb=[np.array([r[i] for r in ends]) for i in range(4)]
    angles=np.degrees(np.arccos(np.clip(np.sum(na*nb,axis=1),-1,1)))
    steps=max(8,int(np.ceil(float(angles.max())/8)))
    h,w=128,2048;vertices=[];desired=[];tris=[]
    def uv(s,t):return [(.5+s*(w-1))/w,(.5+t*(h-1))/h]
    def append(point,weights,tex,normal):
        pairs=list(weights.items());matrix=sum((skin[i]*weight for i,weight in pairs),np.zeros((4,4)))
        vertex=np.zeros((),dtype=mp.VERTEX);vertex['v'][:3]=np.linalg.solve(matrix,np.r_[point,1])[:3]
        vertex['v'][3:6]=unit(matrix[:3,:3].T@normal);vertex['v'][6:8]=tex
        for j,(i,weight) in enumerate(pairs):vertex['ids'][j]=i;vertex['weights'][j]=weight
        vertices.append(vertex);desired.append(normal)
    for j,s in enumerate(params):append(a[j],ends[j][4],uv(s,0),na[j])
    lower_indices=np.array([int(abs(params-s).argmin()) for s in lower_parameters])
    previous=params;start=0;maximum_offset=0.
    for step in range(1,steps):
        t=step/steps;new_start=len(vertices);positions=cylindrical_loft(a,b,na,nb,points[lower].mean(0),top.mean(0),t);normals=interpolate_normals(na,nb,t)
        maximum_offset=max(maximum_offset,float(np.linalg.norm(positions-(a*(1-t)+b*t),axis=1).max()))
        for j,s in enumerate(params):append(positions[j],mix(ends[j][4],ends[j][5],t),uv(s,t),normals[j])
        tris.extend(zipper(previous,params,start,new_start));previous=params;start=new_start
    upper_start=len(vertices)
    for j,s in enumerate(params):append(b[j],ends[j][5],uv(s,1),nb[j])
    upper_indices=upper_start+np.array([int(abs(params-s).argmin()) for s in tp[:-1]])
    tris.extend(zipper(previous,params,start,upper_start))
    patch=dict(vertices=np.array(vertices,dtype=mp.VERTEX),binds=body['binds'].copy(),triangles=[np.asarray(tris,dtype=int).ravel()],shapes=[])
    patch['aux']=dict(colors=np.ones((len(vertices),4),dtype=np.float32))
    pp=mp.points(patch,worlds);tri=np.asarray(tris);geometric=np.cross(pp[tri[:,1]]-pp[tri[:,0]],pp[tri[:,2]]-pp[tri[:,0]])
    if np.sum(geometric*np.asarray(desired)[tri].mean(1))<0:patch['triangles'][0]=tri[:,::-1].ravel()
    if not np.isfinite(pp).all():raise ValueError('颈部曲面生成了无效坐标')
    bottom_colors=sample(body_image,body['vertices']['v'][lower,6:8])[:,:3]
    top_colors=np.array([source_colors[i,:3] if i>=0 else sample(body_image,body['vertices']['v'][c,6:8])[:3] for i,c in zip(anchors,caps)])
    lower_edges=EdgeColors(body['vertices']['v'],[(p['kept'],body_image)],lower,lp,bottom_colors)
    lower_sampler=lambda x:lower_edges((x+phase)%1)
    upper_sampler=EdgeColors(face['vertices']['v'],surface_textures,anchors,tp,top_colors) if np.all(anchors>=0) else None
    def upper(x):
        if upper_sampler:return upper_sampler(x)
        return np.column_stack([np.interp(x,tp,np.r_[linear(top_colors)[:,c],linear(top_colors)[0,c]]) for c in range(3)])
    x=np.linspace(0,1,w);bottom=lower_sampler(x);high=upper(x)
    trends=np.array([slopes.get(int(i),np.zeros(3)) if i>=0 else np.zeros(3) for i in anchors])
    slope=np.column_stack([np.interp(x,tp,np.r_[trends[:,c],trends[0,c]]) for c in range(3)])
    distances=np.linalg.norm(b-a,axis=1);distance=np.interp(x,params,distances)
    rgb=srgb(gradient(bottom[None],high[None],-slope[None]*distance[None,:,None],np.linspace(1,0,h)[:,None]))
    atlas=np.concatenate([np.rint(rgb*255).astype(np.uint8),np.full((h,w,1),255,np.uint8)],axis=2)
    # Audit the final quantized atlas at independent edge locations, not merely
    # at the vertices used to construct it. A material UV discontinuity remains
    # an authored discontinuity and is explicitly recorded below.
    checks=np.linspace(0,1,4097);xuv=(.5+checks*(w-1))/w
    def color_error(t,sampler):
        actual=sample(atlas,np.c_[xuv,np.full(len(checks),(.5+t*(h-1))/h)])[:,:3]
        error=np.max(abs(actual-srgb(sampler(checks))),axis=1)*255
        return dict(max_uint8=float(error.max()),p95_uint8=float(np.percentile(error,95)))
    ps=mp.skin(patch,worlds);pn=unit(np.einsum('nij,nj->ni',np.linalg.inv(ps[:,:3,:3]).transpose(0,2,1),patch['vertices']['v'][:,3:6]))
    normal_error=lambda actual,target:float(np.degrees(np.arccos(np.clip(np.sum(unit(actual)*unit(target),axis=1),-1,1))).max())
    retained=copy.deepcopy(body);retained['triangles'][0]=p['kept'].ravel()
    proof=dict(body_vertices_moved=0,head_vertices_moved=0,head_added_faces=0,body_removed_triangles=p['removed'],
        atlas_size=[h,w],
        patch_vertices=len(vertices),patch_triangles=len(tris),partial_source_head=p['partial'],upper_start=upper_start,
        lower_indices=lower_indices.tolist(),upper_indices=upper_indices.tolist(),
        surface_method='level native neck cut; azimuth-aligned cubic radius loft; spherical axial normals',axial_steps=steps,
        added_native_cut_vertices=p.get('added_cut_vertices',0),
        boundary_parameterization=lmethod,lower_phase_turns=phase,
        max_axial_normal_step_degrees=float(angles.max()/steps),maximum_curve_offset_m=maximum_offset,
        bottom_gap=float(np.linalg.norm(pp[lower_indices]-points[lower],axis=1).max()),
        top_gap=float(np.linalg.norm(pp[upper_indices][anchors>=0]-top[anchors>=0],axis=1).max()),
        bottom_normal_error_degrees=normal_error(pn[lower_indices],lower_normals),
        top_normal_error_degrees=normal_error(pn[upper_indices],top_normals),
        texture_boundary=dict(method='source triangle UV edge sampling; texel-center atlas coordinates',lower=color_error(0,lower_sampler),upper=color_error(1,upper),
            lower_missing_edges=lower_edges.missing,upper_missing_edges=upper_sampler.missing if upper_sampler else list(range(len(top)))))
    return retained,patch,atlas,proof
