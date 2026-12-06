"""Reconstruct only the optional body's upper neck. Never edit source head data."""
import copy
from collections import Counter
import numpy as np
from . import mesh_payload as mp
from .body_color import sample,linear,srgb,gradient

def loops(points,triangles):
    used=np.unique(triangles)
    _,rep,inv=np.unique(np.round(points[used],6),axis=0,return_index=True,return_inverse=True)
    representative=used[rep];lookup=np.full(len(points),-1,int);lookup[used]=inv
    counts=Counter(tuple(sorted((int(a),int(b)))) for row in lookup[triangles] if len(set(row))==3 for a,b in zip(row,np.roll(row,-1)))
    adj={}
    for (a,b),n in counts.items():
        if n==1:adj.setdefault(a,set()).add(b);adj.setdefault(b,set()).add(a)
    seen=set();result=[]
    for start in adj:
        if start in seen:continue
        todo=[start];component=set()
        while todo:
            v=todo.pop()
            if v in component:continue
            component.add(v);todo.extend(adj[v]-component)
        seen|=component
        if len(component)<6 or any(len(adj[v])!=2 for v in component):continue
        order=[start];prior=-1;v=start
        while True:
            nxt=next(x for x in sorted(adj[v]) if x!=prior)
            if nxt==start:break
            order.append(nxt);prior,v=v,nxt
            if len(order)>len(component):raise ValueError('颈部边界遍历失败')
        result.append(representative[order])
    return result

def lower_arc(loop,points,band):
    low=int(np.argmin(points[loop,1]));limit=points[loop[low],1]+band;left=right=low
    for _ in range(len(loop)-1):
        nxt=(left-1)%len(loop)
        if points[loop[nxt],1]>limit or nxt==right:break
        left=nxt
    for _ in range(len(loop)-1):
        nxt=(right+1)%len(loop)
        if points[loop[nxt],1]>limit or nxt==left:break
        right=nxt
    out=[];i=left
    while True:
        out.append(int(loop[i]))
        if i==right:break
        i=(i+1)%len(loop)
    if len(out)<3 or len(out)>=len(loop):raise ValueError('无法可靠区分下颌边界与后脑开口')
    return np.array(out)

def parameters(p):
    length=np.linalg.norm(np.roll(p,-1,axis=0)-p,axis=1)
    if np.any(length<1e-8):raise ValueError('颈部边界含零长度边')
    return np.r_[0,np.cumsum(length)]/length.sum()


def signed_area_xz(points):
    q=np.asarray(points)[:,[0,2]]
    return float(np.sum(q[:,0]*np.roll(q[:,1],-1)-q[:,1]*np.roll(q[:,0],-1)))

def row(vertex):
    return {int(i):float(w) for i,w in zip(vertex['ids'],vertex['weights']) if w>1e-8}

def mix(a,b,t):
    out={k:w*(1-t) for k,w in a.items()}
    for k,w in b.items():out[k]=out.get(k,0)+w*t
    pairs=sorted(out.items(),key=lambda kv:-kv[1])[:4];total=sum(w for _,w in pairs)
    return {k:w/total for k,w in pairs if w>1e-8}

def plan(body,worlds,names,face,face_tri,neck,head,ring,cut_fraction=.12):
    points=mp.points(body,worlds);source=face['vertices']['v'][:,:3]
    cap=points[ring];center=cap.mean(0);width=max(np.ptp(cap[:,0]),np.ptp(cap[:,2]));length=np.linalg.norm(head-neck)
    candidates=[l for l in loops(source,face_tri) if source[l,0].min()<neck[0]<source[l,0].max() and source[l,1].min()<head[1]+length*.4 and source[l,1].max()>neck[1]-length*.6]
    if not candidates:raise ValueError('没有可靠的源头颈边界；原始模型仍可独立导出')
    upper=min(candidates,key=lambda l:source[l,1].min());partial=np.ptp(source[upper,1])>length
    if partial:upper=lower_arc(upper,source,width*.55)
    az=lambda p:np.mod(np.arctan2(p[:,2]-center[2],p[:,0]-center[0]),2*np.pi)
    angle=az(source[upper]);span=np.unwrap(angle)
    if (span[-1]-span[0] if partial else signed_area_xz(source[upper]))<0:upper=upper[::-1];angle=az(source[upper])
    top=source[upper].tolist();anchors=upper.tolist();cap_ids=[-1]*len(upper)
    if partial:
        start=angle[0];covered=(angle[-1]-start)%(2*np.pi)
        rear=sorted([(int(i),float((a-start)%(2*np.pi))) for i,a in zip(ring,az(cap)) if (a-start)%(2*np.pi)>covered+1e-6],key=lambda p:p[1])
        for i,_ in rear:top.append(points[i].tolist());anchors.append(-1);cap_ids.append(i)
    top=np.array(top);anchors=np.array(anchors);cap_ids=np.array(cap_ids)
    if len(top)<6:raise ValueError('颈部连接边界不足')
    cut=source[upper,1].min()-width*cut_fraction
    tri=body['triangles'][0].reshape(-1,3);_,weld=np.unique(np.round(points,6),axis=0,return_inverse=True);wt=weld[tri]
    # Stop at the cut plane, not at a bone-weight threshold. Clipping only one
    # of two neighboring triangles creates cracks where their weights differ.
    eligible=points[tri,1].max(1)>cut;adj={}
    for i in np.flatnonzero(eligible):
        for v in wt[i]:adj.setdefault(int(v),[]).append(int(i))
    todo=[i for v in weld[ring] for i in adj.get(int(v),[])];removed=set()
    while todo:
        i=todo.pop()
        if i in removed:continue
        removed.add(i)
        for v in wt[i]:todo.extend(j for j in adj.get(int(v),[]) if j not in removed)
    if not removed:raise ValueError('无法建立局部身体颈部切口')
    from .neck_cut import clip
    original_count=len(body['vertices'])
    body,points,keep=clip(body,worlds,points,tri,removed,cut)
    lower=min(loops(points,keep),key=lambda l:np.linalg.norm(points[l].mean(0)-center))
    if np.linalg.norm(points[lower].mean(0)-center)>width*2:raise ValueError('身体切口超出了颈部区域')
    if signed_area_xz(points[lower])<0:lower=lower[::-1]
    # Height differences must not rotate the seam to another side of the neck.
    # Pair the same azimuth, not the closest point in three-dimensional space.
    low_center=points[lower].mean(0);top_center=top.mean(0)
    low_angle=np.arctan2(points[lower,2]-low_center[2],points[lower,0]-low_center[0])
    top_angle=np.arctan2(top[0,2]-top_center[2],top[0,0]-top_center[0])
    angular_distance=abs(np.angle(np.exp(1j*(low_angle-top_angle))))
    lower=np.roll(lower,-int(np.argmin(angular_distance)))
    return dict(body=body,added_cut_vertices=len(body['vertices'])-original_count,points=points,top=top,anchors=anchors,cap_ids=cap_ids,lower=lower,kept=keep,
                upper=upper,partial=bool(partial),width=width,removed=len(removed),center=center)

def build(body,worlds,names,face,p,source_colors,slopes,body_image,surface_textures=()):
    from .neck_loft import build as smooth_build
    return smooth_build(body,worlds,names,face,p,source_colors,slopes,body_image,surface_textures)
