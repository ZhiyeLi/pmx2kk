"""Boundary-constrained neck loft and source-UV edge sampling."""
import numpy as np
from pathlib import Path
from .body_color import sample,linear


def unit(v):
    v=np.asarray(v,dtype=float)
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)


def ring_parameters(points,center):
    """Match star-shaped neck rings by angle; retain ordered arcs otherwise."""
    from .body_bridge import parameters
    q=np.asarray(points)-center;angles=np.arctan2(q[:,2],q[:,0])
    delta=np.angle(np.exp(1j*(np.roll(angles,-1)-angles)))
    if np.all(delta>1e-6) and abs(delta.sum()-2*np.pi)<1e-5:
        return np.r_[0,np.cumsum(delta)]/(2*np.pi),'azimuth'
    return parameters(points),'ordered arc fallback'


def interpolate_normals(a,b,t):
    a=unit(a);b=unit(b);dot=np.clip(np.sum(a*b,axis=-1),-1,1)
    angle=np.arccos(dot);t=np.asarray(t)
    # Opposed normals have no unique shortest arc. A deterministic orthogonal
    # direction avoids a zero-length normal halfway through such an arc.
    tangent=b-a*dot[...,None];length=np.linalg.norm(tangent,axis=-1)
    axis=np.eye(3)[np.argmin(abs(a),axis=-1)]
    fallback=unit(axis-a*np.sum(axis*a,axis=-1)[...,None])
    tangent=np.where((length>1e-8)[...,None],unit(tangent),fallback)
    return unit(a*np.cos(angle*t)[...,None]+tangent*np.sin(angle*t)[...,None])


def zipper(a,b,start_a,start_b):
    """Join ordered, differently sampled rings without resampling endpoints."""
    i=j=0;tri=[]
    while i<len(a)-1 or j<len(b)-1:
        x=a[i+1] if i<len(a)-1 else np.inf;y=b[j+1] if j<len(b)-1 else np.inf
        if x<y:tri.append([start_a+i,start_b+j,start_a+i+1]);i+=1
        else:tri.append([start_a+i,start_b+j,start_b+j+1]);j+=1
    return tri


def cylindrical_loft(a,b,na,nb,ca,cb,t):
    """Keep each neck meridian ordered while matching endpoint tangent planes."""
    ra=a[:,[0,2]]-ca[[0,2]];rb=b[:,[0,2]]-cb[[0,2]]
    la=np.linalg.norm(ra,axis=1);lb=np.linalg.norm(rb,axis=1)
    aa=np.arctan2(ra[:,1],ra[:,0]);ab=np.arctan2(rb[:,1],rb[:,0]);angle=np.angle(np.exp(1j*(ab-aa)))
    dy=b[:,1]-a[:,1];dc=cb[[0,2]]-ca[[0,2]]
    def slope(n,radial,radius):
        radial=unit(radial);around=np.c_[-radial[:,1],radial[:,0]]
        fixed=dc+around*(radius*angle)[:,None]
        return -(n[:,1]*dy+np.sum(n[:,[0,2]]*fixed,axis=1))/np.maximum(np.sum(n[:,[0,2]]*radial,axis=1),.05)
    da=slope(na,ra,la);db=slope(nb,rb,lb)
    # A positive-radius cubic Bezier cannot fold through the neck center. This
    # bound activates only for pathological authored normals or narrow rings.
    da=np.maximum(da,-2.7*la);db=np.minimum(db,2.7*lb)
    radius=(2*t**3-3*t*t+1)*la+(t**3-2*t*t+t)*da+(-2*t**3+3*t*t)*lb+(t**3-t*t)*db
    theta=aa+angle*t;center=ca*(1-t)+cb*t
    return np.c_[center[0]+radius*np.cos(theta),a[:,1]*(1-t)+b[:,1]*t,center[2]+radius*np.sin(theta)]


class EdgeColors:
    """Sample actual material UVs along each edge, including UV-split vertices."""
    def __init__(self,vertices,surfaces,ring,parameters,fallback):
        self.ring=np.asarray(ring);self.parameters=parameters;self.fallback=fallback
        self.edges={};self.images={};self.missing=[]
        def key(p):return tuple(np.round(p,6))
        requested={tuple(sorted((key(vertices[a,:3]),key(vertices[b,:3])))) for a,b in zip(ring,np.roll(ring,-1))}
        for slot,(triangles,texture) in enumerate(surfaces):
            used=[]
            for tri in np.asarray(triangles).reshape(-1,3):
                for a,b in zip(tri,np.roll(tri,-1)):
                    pa,pb=key(vertices[a,:3]),key(vertices[b,:3]);edge=tuple(sorted((pa,pb)))
                    if edge in requested:used.append((edge,pa,vertices[a,6:8],vertices[b,6:8]))
            if not used:continue
            if isinstance(texture,(str,Path)):
                from PIL import Image
                with Image.open(texture) as im:image=np.asarray(im.convert('RGBA'))
            else:image=np.asarray(texture)
            self.images[slot]=image
            for edge,pa,u,v in used:self.edges.setdefault(edge,(pa,u.copy(),v.copy(),slot))
        self.segments=[]
        for i,(a,b) in enumerate(zip(ring,np.roll(ring,-1))):
            pa,pb=key(vertices[a,:3]),key(vertices[b,:3]);row=self.edges.get(tuple(sorted((pa,pb))))
            if row is None:self.segments.append(None);self.missing.append(i);continue
            start,u,v,slot=row
            self.segments.append((u,v,slot) if start==pa else (v,u,slot))

    def __call__(self,x):
        x=np.asarray(x);seg=np.clip(np.searchsorted(self.parameters,x,side='right')-1,0,len(self.ring)-1)
        frac=(x-self.parameters[seg])/np.maximum(self.parameters[seg+1]-self.parameters[seg],1e-12)
        out=np.empty((*x.shape,3))
        for i in np.unique(seg):
            selected=seg==i;t=frac[selected,None];edge=self.segments[int(i)]
            if edge is None:
                a,b=self.fallback[i],self.fallback[(i+1)%len(self.ring)]
                out[selected]=linear(a)*(1-t)+linear(b)*t
            else:
                a,b,slot=edge;out[selected]=linear(sample(self.images[slot],a*(1-t)+b*t)[:,:3])
        return out
