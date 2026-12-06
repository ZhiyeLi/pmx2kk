"""Reclassify authored head skin from the outfit; never invent a scalp surface."""
import numpy as np
from . import mesh_payload as mp
from .body_bridge import loops
from .body_color import sample,linear

def hull(points):
    points=sorted(set(map(tuple,points)))
    if len(points)<3:return np.array(points)
    def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def side(seq):
        out=[]
        for p in seq:
            while len(out)>1 and cross(out[-2],out[-1],p)<=0:out.pop()
            out.append(p)
        return out
    return np.array(side(points)[:-1]+side(points[::-1])[:-1])

def inside_hair(points,hair,width):
    result=np.ones(len(points),bool)
    if len(hair)<3:return result
    for i,p in enumerate(points):
        near=hair[abs(hair[:,1]-p[1])<width*.18][:,[0,2]]
        poly=hull(near)
        if len(poly)<3:continue
        edge=np.roll(poly,-1,axis=0)-poly;v=p[[0,2]]-poly
        result[i]=np.all(edge[:,0]*v[:,1]-edge[:,1]*v[:,0]>=-width*.002*np.linalg.norm(edge,axis=1))
    return result

def recover(face,face_tri,outfit,hair,textures,face_colors):
    from PIL import Image
    fp=face['vertices']['v'][:,:3];op=outfit['vertices']['v'][:,:3];uv=outfit['vertices']['v'][:,6:8]
    used=np.unique(face_tri);skin=fp[used];floor=float(skin[:,1].min());width=float(np.ptp(skin[:,0]));center=(skin.min(0)+skin.max(0))/2
    boundaries=loops(fp,face_tri)
    boundary=np.unique(np.concatenate(boundaries)) if boundaries else np.array([],int)
    tolerance=max(width*2e-4,2e-6)
    # Welding is used only for connectivity; exported positions/UVs are not moved.
    scale=1/tolerance;key=lambda p:tuple(np.rint(p*scale).astype(np.int64))
    face_keys={key(p) for p in fp[boundary]}
    face_rgb=face_colors[used,:3];light=linear(face_rgb)@np.array([.2126,.7152,.0722]);bright=face_rgb[np.argmax(light)]
    chroma=bright/max(bright.sum(),1e-8);max_light=max(light.max(),1e-8)
    candidates=[];skin_votes=[];areas=[];colors=np.zeros((len(op),4));assigned=np.zeros(len(op),bool)
    for slot,flat in enumerate(outfit['triangles']):
        tri=flat.reshape(-1,3);p=op[tri];c=p.mean(1)
        region=(p[:,:,1].min(1)>=floor-tolerance)&(c[:,1]<=skin[:,1].max()+width*.12)&(abs(c[:,0]-center[0])<width*.62)
        ids=np.flatnonzero(region)
        if not len(ids):continue
        with Image.open(textures[slot]) as image:im=np.asarray(image.convert('RGBA'))
        rgba=sample(im,uv[tri[ids]].mean(1));rgb=rgba[:,:3]
        tint=rgb/np.maximum(rgb.sum(1)[:,None],1e-8)
        is_skin=(rgba[:,3]>.9)&(linear(rgb)@np.array([.2126,.7152,.0722])>max_light*.22)&(np.linalg.norm(tint-chroma,axis=1)<.085)
        used=np.unique(tri[ids]);inside=np.zeros(len(op),bool);inside[used]=inside_hair(op[used],hair,width)
        allowed=inside[tri[ids]].all(1)
        for k in np.flatnonzero(allowed):
            ti=ids[k]
            row=tri[ti];keys=tuple(key(p) for p in op[row])
            candidates.append((slot,int(ti),row,keys))
            skin_votes.append(bool(is_skin[k]));areas.append(float(np.linalg.norm(np.cross(op[row[1]]-op[row[0]],op[row[2]]-op[row[0]]))))
            fresh=row[~assigned[row]];colors[fresh]=sample(im,uv[fresh]);assigned[fresh]=True
    # Classify connected material components, not individual painted triangles:
    # a dark authored neck shadow must not become a triangular hole.
    same_material={}
    for i,(slot,_,_,keys) in enumerate(candidates):
        for k in keys:same_material.setdefault((slot,k),[]).append(i)
    seen_components=set();accepted=set();rejected=0
    for start in range(len(candidates)):
        if start in seen_components:continue
        todo=[start];component=set()
        while todo:
            i=todo.pop()
            if i in component:continue
            component.add(i);slot,_,_,keys=candidates[i]
            for k in keys:todo.extend(j for j in same_material[(slot,k)] if j not in component)
        seen_components|=component
        total=sum(areas[i] for i in component);skin_area=sum(areas[i] for i in component if skin_votes[i])
        if total>1e-12 and skin_area/total>=.6:accepted|=component
        else:rejected+=1
    candidates=[c for i,c in enumerate(candidates) if i in accepted]
    adjacency={}
    for i,(_,_,_,keys) in enumerate(candidates):
        for k in keys:adjacency.setdefault(k,[]).append(i)
    seeds=[i for i,c in enumerate(candidates) if any(k in face_keys for k in c[3])]
    seen=set();todo=list(seeds)
    while todo:
        i=todo.pop()
        if i in seen:continue
        seen.add(i)
        for k in candidates[i][3]:todo.extend(j for j in adjacency[k] if j not in seen)
    selected=[];signatures=set();remove=[set() for _ in outfit['triangles']]
    for i in sorted(seen):
        slot,ti,row,keys=candidates[i];signature=tuple(sorted(keys));remove[slot].add(ti)
        if signature not in signatures:selected.append((slot,ti,row));signatures.add(signature)
    # Outline/double-sided duplicates can use different materials. Reclassify
    # their matching triangles too, without copying a second coincident surface.
    for slot,flat in enumerate(outfit['triangles']):
        for ti,row in enumerate(flat.reshape(-1,3)):
            if tuple(sorted(key(p) for p in op[row])) in signatures:remove[slot].add(ti)
    ids=np.unique(np.concatenate([r for _,_,r in selected])) if selected else np.array([],int)
    index={int(v):i for i,v in enumerate(ids)};slots=sorted(set(s for s,_,_ in selected))
    triangles=[np.array([[index[int(v)] for v in r] for s,_,r in selected if s==slot],dtype=int).ravel() for slot in slots]
    recovered=dict(vertices=outfit['vertices'][ids].copy(),triangles=triangles,shapes=[],binds=np.zeros((0,4,4)))
    combined=dict(face);combined['vertices']=np.concatenate([face['vertices'],recovered['vertices']])
    combined_tri=np.concatenate([face_tri]+[t.reshape(-1,3)+len(fp) for t in triangles])
    combined_colors=np.concatenate([face_colors,colors[ids]])
    proof=dict(source_skin_triangles=len(selected),source_vertices=len(ids),source_material_slots=slots,
               source_vertex_indices=ids.tolist(),outfit_removed_triangles=[sorted(x) for x in remove],
               source_floor_m=floor,hair_envelope_filter=True,source_uv_preserved=True,
               invented_head_triangles=0,geometry_weld_tolerance_m=tolerance,
               rejected_non_skin_components=rejected,
               connected_seed_triangles=len(seeds),combined_boundary_lengths=[len(x) for x in loops(combined['vertices']['v'][:,:3],combined_tri)])
    return recovered,combined,combined_tri,combined_colors,proof
