"""Local neck reconstruction, preserving original native vertices and skinning.
The portable descriptor applies only to this measured native mesh, not game assets.
"""
import numpy as np
from facefit import boundary_components


def ordered_loops(vertices,triangles):
    # Weld only the requested surface. A coincident vertex in another material
    # can carry different head/neck weights and must not become its representative.
    used=np.unique(triangles)
    _,local_rep,local_inv=np.unique(np.round(vertices[used],6),axis=0,return_index=True,return_inverse=True)
    rep=used[local_rep];inv=np.full(len(vertices),-1,dtype=int);inv[used]=local_inv;counts={}
    for tri in inv[triangles]:
        for a,b in zip(tri,np.roll(tri,-1)):
            if a!=b:k=tuple(sorted((int(a),int(b))));counts[k]=counts.get(k,0)+1
    adj={}
    for (a,b),n in counts.items():
        if n==1:adj.setdefault(a,set()).add(b);adj.setdefault(b,set()).add(a)
    seen=set();loops=[]
    for start in adj:
        if start in seen:continue
        component=set();pending=[start]
        while pending:
            a=pending.pop()
            if a in component:continue
            component.add(a);pending.extend(adj[a]-component)
        seen|=component
        if len(component)<6 or any(len(adj[a])!=2 for a in component):continue
        path=[start];prior=-1;current=start
        while True:
            nxt=next(a for a in adj[current] if a!=prior)
            if nxt==start:break
            path.append(nxt);prior,current=current,nxt
            if len(path)>len(component):raise ValueError('Boundary traversal failed')
        loops.append(rep[path])
    return loops



def _row(model,index,names):
    return {names[b]:float(w) for b,w in zip(model.indices[index],model.weights[index]) if w>1e-8}

def _mix(a,b,t):
    out={n:w*(1-t) for n,w in a.items()}
    for n,w in b.items():out[n]=out.get(n,0)+w*t
    pairs=sorted(out.items(),key=lambda x:-x[1])[:4];total=sum(w for n,w in pairs)
    return {n:w/total for n,w in pairs if w>1e-8}

def _arc(loop,points,band):
    """Contiguous lower jaw arc, never the forehead/back-skull perimeter."""
    low=int(np.argmin(points[loop,1]));limit=points[loop[low],1]+band
    left=right=low
    for _ in range(len(loop)-1):
        nxt=(left-1)%len(loop)
        if points[loop[nxt],1]>limit or nxt==right:break
        left=nxt
    for _ in range(len(loop)-1):
        nxt=(right+1)%len(loop)
        if points[loop[nxt],1]>limit or nxt==left:break
        right=nxt
    ids=[];i=left
    while True:
        ids.append(int(loop[i]))
        if i==right:break
        i=(i+1)%len(loop)
    if len(ids)<3 or len(ids)>=len(loop):raise ValueError('No localized lower-jaw boundary arc')
    return np.array(ids)

def _topological_boundary(entries,authored,partial):
    """Parameterize a concave source boundary without changing its adjacency.

    Angular sorting is valid only for star-shaped openings. Fallback uses the
    actual edge walk, closes a partial jaw with the native rear arc, and assigns
    monotonically increasing arc-length parameters to the NEW patch rings.
    """
    lookup={e['source']:e for e in entries if e['source']>=0}
    source=[lookup[int(i)] for i in authored]
    aa=np.unwrap([e['angle'] for e in source])
    winding=float(np.angle(np.exp(1j*(np.roll(aa,-1)-aa))).sum()) if not partial else float(aa[-1]-aa[0])
    if winding<0:source=source[::-1]
    start=source[0]['angle'];span=(source[-1]['angle']-start)%(2*np.pi)
    rear=sorted([e for e in entries if e['source']<0],key=lambda e:(e['angle']-start)%(2*np.pi))
    if partial and any((e['angle']-start)%(2*np.pi)<span-1e-6 for e in rear):
        raise ValueError('Partial neck rear arc overlaps source jaw; automatic bridge refused')
    ordered=source+rear
    q=np.array([e['point'] for e in ordered]);length=np.linalg.norm(np.roll(q,-1,axis=0)-q,axis=1)
    if np.any(length<1e-9) or length.sum()<1e-8:raise ValueError('Degenerate neck boundary')
    angles=np.mod(start+np.r_[0,np.cumsum(length[:-1])]/length.sum()*2*np.pi,2*np.pi)
    first=int(np.argmin(angles));ordered=ordered[first:]+ordered[:first];angles=np.roll(angles,-first)
    for e,a in zip(ordered,angles):e['angle']=float(a)
    # Explicitly preserve all source edges, including the full-loop closing edge.
    pairs={(a['source'],b['source']) for a,b in zip(ordered,ordered[1:]+ordered[:1])}
    edges=list(zip(authored,authored[1:]))+([] if partial else [(authored[-1],authored[0])])
    if any((int(a),int(b)) not in pairs and (int(b),int(a)) not in pairs for a,b in edges):raise ValueError('Source neck adjacency changed')
    return ordered,angles

def build(model,profile,geometry):
    mods={m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']}
    world=model.pose(profile['body_parameters'],mods);native=model.mesh(profile['body_parameters'],mods)
    source=geometry['vertices']*profile['uniform_source_scale']+profile['source_uniform_offset']
    face=geometry['triangles'][geometry['face_triangles']];ring=np.array(profile['neck_fit']['ring_vertices'])
    cap=native[ring];center=cap.mean(0);width=max(np.ptp(cap[:,0]),np.ptp(cap[:,2]))
    neck=world[model.ids['cf_j_neck'],:3,3];head=world[model.ids['cf_j_head'],:3,3];length=np.linalg.norm(head-neck)
    candidates=[]
    for loop in ordered_loops(source,face):
        q=source[loop];lo=q.min(0);hi=q.max(0)
        if lo[0]<neck[0]<hi[0] and lo[1]<head[1]+length*.4 and hi[1]>neck[1]-length*.6:candidates.append(loop)
    if not candidates:raise ValueError('No reliable source neck or lower jaw boundary')
    authored=min(candidates,key=lambda ids:source[ids,1].min());partial=np.ptp(source[authored,1])>length
    if partial:authored=_arc(authored,source,width*.55)
    top_source=source[authored]
    # Remove a connected strip of upper neck faces, without moving ANY old vertex.
    cut=float(top_source[:,1].min()-width*.12)
    _,weld=np.unique(np.round(native,6),axis=0,return_inverse=True);wt=weld[model.triangles]
    from body_fit import native_masks
    neck_bones=np.array([n in ['cf_j_neck','cf_j_head'] for n in native_masks(model)])
    neck_strength=(neck_bones[model.indices]*model.weights).sum(1)
    eligible=(native[model.triangles,1].max(1)>cut)&(neck_strength[model.triangles].mean(1)>.2)
    adjacency={}
    for i,tri in enumerate(wt):
        if eligible[i]:
            for v in tri:adjacency.setdefault(int(v),[]).append(i)
    pending=[i for v in weld[ring] for i in adjacency.get(int(v),[])];removed=set()
    while pending:
        i=pending.pop()
        if i in removed:continue
        removed.add(i)
        for v in wt[i]:pending.extend(j for j in adjacency.get(int(v),[]) if j not in removed)
    if not removed:raise ValueError('Native neck trim did not remove a local strip')
    keep=np.array([i not in removed for i in range(len(wt))]);kept=model.triangles[keep]
    loops=ordered_loops(native,kept)
    lower=min(loops,key=lambda ids:np.linalg.norm(native[ids].mean(0)-center))
    if np.linalg.norm(native[lower].mean(0)-center)>width*2:raise ValueError('Neck cut boundary escaped its local region')
    # Real X/Z azimuth, never the old face X/Y-to-neck-circle mapping.
    ang=lambda pts:np.mod(np.arctan2(pts[:,2]-center[2],pts[:,0]-center[0]),2*np.pi)
    la=ang(native[lower])
    # A cut across triangles forms a stair-step boundary. Preserve its mesh
    # traversal: sorting coincident azimuths can reverse individual edges.
    if np.angle(np.exp(1j*(np.roll(la,-1)-la))).sum()<0:lower=lower[::-1];la=la[::-1]
    start=int(np.argmin(la));lower=np.roll(lower,-start);la=np.roll(la,-start)
    la=np.maximum.accumulate(np.unwrap(la))
    names=[model.names[i] for i in model.body_bones];bind=list(model.bind)
    entries=[dict(point=source[i],row=geometry['weights'][i],source=int(i),angle=float(a)) for i,a in zip(authored,ang(top_source))]
    if partial:
        aa=np.sort(ang(top_source));gaps=np.mod(np.roll(aa,-1)-aa,2*np.pi);gi=int(np.argmax(gaps));start=aa[gi];gap=gaps[gi]
        for idx,a in zip(ring,ang(cap)):
            offset=(a-start)%(2*np.pi)
            if 1e-5<offset<gap-1e-5:entries.append(dict(point=native[idx],row=_row(model,int(idx),names),source=-1,angle=float(a)))
    entries.sort(key=lambda e:e['angle']);angles=np.array([e['angle'] for e in entries])
    if len(entries)<6:raise ValueError('Insufficient neck reconstruction boundary')
    # Angular ordering must retain authored jaw adjacency, not silently reorder it.
    pairs={(a['source'],b['source']) for a,b in zip(entries,entries[1:]+entries[:1])}
    boundary_parameterization='azimuth / original adjacency verified'
    edges=list(zip(authored,authored[1:]))+([] if partial else [(authored[-1],authored[0])])
    if any((int(a),int(b)) not in pairs and (int(b),int(a)) not in pairs for a,b in edges):
        entries,angles=_topological_boundary(entries,authored,partial)
        boundary_parameterization='original edge traversal / arc length for concave boundary'
    def below(angle):
        k=int(np.searchsorted(la,angle))%len(lower);prev=(k-1)%len(lower);a0=la[prev];a1=la[k]+(2*np.pi if k==0 else 0);a=angle+(2*np.pi if angle<a0 else 0);u=float(np.clip((a-a0)/(a1-a0),0,1))
        i,j=int(lower[prev]),int(lower[k]);return (native[i]*(1-u)+native[j]*u,_mix(_row(model,i,names),_row(model,j,names),u),i,j,u)
    for e in entries:
        e['row']={n:w for n,w in e['row'].items() if w>1e-8 and n in model.ids}
        if not e['row']:raise ValueError('Unmapped local neck endpoint')
        for name in e['row']:
            if name not in names:names.append(name);bind.append(np.linalg.inv(np.array(profile['bind_matrices'][name]).reshape(4,4)))
    skin=world[[model.ids[name] for name in names]]@np.array(bind)
    n=len(native);m=len(entries);added=[];positions=[];anchors=[]
    def encode(point,row,normal=None):
        pairs=sorted(row.items(),key=lambda z:-z[1])[:4];total=sum(w for _,w in pairs);ids=[names.index(name) for name,w in pairs];ws=[w/total for name,w in pairs];matrix=sum(skin[i]*w for i,w in zip(ids,ws))
        q=np.linalg.solve(matrix,np.r_[point,1])[:3]
        return q,ids,ws,matrix
    for t in [.5,1.]:
        for e in entries:
            low,lr,i,j,u=below(e['angle']);point=low*(1-t)+e['point']*t;row=_mix(lr,e['row'],t)
            q,ids,ws,matrix=encode(point,row);index=n+len(added);added.append(dict(position=q.tolist(),bones=ids,weights=ws,uvA=i,uvB=j,uvT=u));positions.append(point)
            if e['source']>=0:
                aq,ai,aw,_=encode(e['point'],e['row'])
                anchors.append(dict(index=index,position=aq.tolist(),bones=ai,weights=aw,weight=t,source_index=e['source']))
    # Zipper bottom boundary to a new middle ring; only NEW surface stretches in animation.
    triangles=[];i=j=0
    while i<len(lower) or j<m:
        nb=la[(i+1)%len(lower)]+(2*np.pi if i+1>=len(lower) else 0) if i<len(lower) else np.inf
        nt=angles[(j+1)%m]+(2*np.pi if j+1>=m else 0) if j<m else np.inf
        a=int(lower[i%len(lower)]);b=n+j%m
        if nb<nt:triangles.append([a,b,int(lower[(i+1)%len(lower)])]);i+=1
        else:triangles.append([a,b,n+(j+1)%m]);j+=1
    for j in range(m):
        k=(j+1)%m;triangles.extend([[n+j,n+m+j,n+k],[n+k,n+m+j,n+m+k]])
    triangles=np.array(triangles);allpoints=np.vstack([native,positions])
    _,weld=np.unique(np.round(allpoints,6),axis=0,return_inverse=True)
    from collections import Counter
    directed=[(int(a),int(b)) for row in weld[kept] for a,b in zip(row,np.roll(row,-1)) if a!=b]
    counts=Counter(tuple(sorted(e)) for e in directed)
    old_edges={e for e in directed if counts[tuple(sorted(e))]==1}
    same=opposite=0
    for row in weld[triangles]:
        for a,b in zip(row,np.roll(row,-1)):
            same+=(int(a),int(b)) in old_edges;opposite+=(int(b),int(a)) in old_edges
    if same and opposite:raise ValueError('Neck patch has inconsistent lower winding')
    if not(same or opposite):raise ValueError('Neck patch is not attached to retained native topology')
    if same:triangles=triangles[:,::-1]
    alltri=np.vstack([kept,triangles]);fn=np.cross(allpoints[alltri[:,1]]-allpoints[alltri[:,0]],allpoints[alltri[:,2]]-allpoints[alltri[:,0]]);normals=np.zeros_like(allpoints)
    for k in range(3):np.add.at(normals,alltri[:,k],fn)
    radial_norm=allpoints.copy();radial_norm[:,1]=0;radial_norm[:,[0,2]]-=center[[0,2]]
    if (normals[n:]*radial_norm[n:]).sum()<0:normals*=-1
    normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-12)
    for j,a in enumerate(added):
        e=entries[j%m];normal=geometry['normals'][e['source']] if j>=m and e['source']>=0 else normals[n+j]
        matrix=sum(skin[i]*w for i,w in zip(a['bones'],a['weights']));normal=matrix[:3,:3].T@normal;normal/=max(np.linalg.norm(normal),1e-12);a['normal']=normal.tolist()
    band=max(width*.65,.015);seam_y=float(top_source[:,1].min())
    return dict(schema=2,boundary_parameterization=boundary_parameterization,vertex_count=n,changes=[],kept_triangles=kept.ravel().tolist(),added=added,triangles=triangles.ravel().tolist(),morph_anchors=anchors,bones=names,bindposes=[np.array(b).ravel().tolist() for b in bind],source_boundary_vertices=len(authored),partial_source_head=bool(partial),method='local neck face removal / lower jaw or neck opening reconstruction / existing vertices and skin unchanged',maximum_neck_change=0.,maximum_boundary_gap=0.,removed_faces=len(removed),retained_faces=len(kept),source_boundary_indices=authored.tolist(),boundary=top_source.tolist(),center=center.tolist(),width=width,seam_y=seam_y,lower=cut-band,upper=seam_y+band,body_mask=(np.clip((native[:,1]-(cut-band))/band,0,1)*np.clip((width*.9-np.linalg.norm(native[:,[0,2]]-center[[0,2]],axis=1))/(width*.2),0,1)).tolist(),maximum_patch_y=float(np.max(np.array(positions)[:,1])),original_upper_neck_y=float(cap[:,1].max()),local_jaw_limit_y=float(top_source[:,1].max()),existing_vertices_moved=0)
