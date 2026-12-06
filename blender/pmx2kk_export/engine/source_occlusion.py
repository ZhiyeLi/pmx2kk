"""Solve hidden iris clearance from each PMX eyelid surface, in head-local space.

Only fully closed authored eye endpoints receive a depth correction. The source
neutral mesh and visible eyelid contours are untouched. Native interpolation then
moves the iris behind the lid while closing, including combined gaze poses.
"""
import hashlib
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree


def correct(vertices,deltas,triangles,weights,pivots,names,envelope):
    face_triangles=triangles[(weights.sum(1)[triangles]<1e-6).all(1)]
    if not len(face_triangles):raise ValueError('No eyelid surface for occlusion validation')
    rotations=[np.array(Matrix.Rotation(np.deg2rad(y),3,'Y')@Matrix.Rotation(np.deg2rad(x),3,'X'))
               for x in [-envelope['vertical'],0,envelope['vertical']]
               for y in [-envelope['horizontal'],0,envelope['horizontal']]]
    top=float(vertices[:,2].max()+np.ptp(vertices[:,2])+1.)
    ray_length=float(2.*(np.ptp(vertices[:,2])+1.))
    def surface(points):return BVHTree.FromPolygons(points.tolist(),face_triangles.tolist(),all_triangles=True)
    def depths(bvh,points):
        result=[]
        for x,y,z in points:
            hit,_,_,_=bvh.ray_cast(Vector((x,y,top)),Vector((0,0,-1)),ray_length)
            result.append(z-hit.z if hit is not None else np.inf)
        return np.array(result)
    base=surface(vertices);rows=[];cache={};authored=deltas.copy()
    for side in [0,1]:
        # Eye membership and rotation strength are different concepts. Some
        # rigs deliberately blend the entire iris mostly to the head bone.
        # Use the same significant-influence threshold as iris preflight.
        # Tiny residual weights on adjacent head vertices are not iris skin.
        ids=np.where(weights[:,side]>.01)[0]
        if len(ids)<3:raise ValueError('Too few eye vertices for occlusion validation')
        width=float(np.ptp(vertices[ids,0]));margin=max(width*.001,1e-6)
        eye_triangles=triangles[(weights[:,side][triangles]>.01).all(1)]
        local=np.full(len(vertices),-1,dtype=np.int64);local[ids]=np.arange(len(ids))
        eye_triangles=local[eye_triangles]
        influence=weights[ids,side,None]
        def samples(points):
            t=points[eye_triangles]
            # Include triangle interiors and edge midpoints, so sparse boundary
            # vertices cannot hide a protruding face between samples.
            return np.concatenate([points,t.mean(1),(t[:,0]+t[:,1])*.5,(t[:,1]+t[:,2])*.5,(t[:,2]+t[:,0])*.5])
        visible=max(1,int((depths(base,samples(vertices[ids]))>-margin).sum()))
        for k,name in enumerate(names):
            if not name.startswith('eye_face.'):continue
            pose=vertices+deltas[k];key=(side,hashlib.sha256(pose.tobytes()).digest())
            if key in cache:
                item=dict(cache[key]);item['channel']=name
            else:
                bvh=surface(pose);ratio=float((depths(bvh,samples(pose[ids]))>-margin).sum())/visible
                if ratio>.12:cache[key]=dict(channel=name,closed=False,visible_ratio=ratio);continue
                q=pose[ids];pivot=pivots[side]
                def loss(c,scale=1.):
                    # Match both operations actually written to the renderer:
                    # the weighted corrective shape, then mixed head/eye LBS.
                    # Interpolate triangle samples AFTER skinning its vertices;
                    # varying skin weights do not commute with interpolation.
                    corrected=q+((q-pivot)*(scale-1)-np.array([0.,0.,c]))*influence
                    values=[depths(bvh,samples(corrected+((corrected-pivot)@r.T+pivot-corrected)*influence)).max() for r in rotations]
                    return float(max(values))
                before=loss(0);amount=0.;scale=1.;fallback=False
                if before>-margin:
                    lo=0.;hi=width*.75
                    if loss(hi)>-margin:
                        # A depth-only correction is not monotonic under gaze:
                        # rotation moves a deeply retracted iris sideways beyond
                        # the lid. Search a bounded hidden endpoint around its
                        # own measured eye pivot, never alter the visible lid.
                        candidates=[]
                        for candidate_scale in np.linspace(1.,.2,17):
                            for candidate_depth in np.linspace(0,width*.75,17):
                                if loss(candidate_depth,candidate_scale)<=-margin:
                                    displacement=float(np.linalg.norm(((q-pivot)*(candidate_scale-1)-np.array([0.,0.,candidate_depth]))*influence,axis=1).max())
                                    candidates.append((displacement,float(candidate_scale),float(candidate_depth)));break
                        if not candidates:raise ValueError('Cannot hide closed iris within measured eye envelope: '+name)
                        _,scale,hi=min(candidates);fallback=True;lo=max(0.,hi-width*.75/16)
                        if loss(0,scale)<=-margin:lo=hi=0.

                    for _ in range(16):
                        mid=(lo+hi)*.5
                        if loss(mid,scale)>-margin:lo=mid
                        else:hi=mid
                    amount=hi
                # Endpoint clearance must not be linearly mixed into a still
                # visible iris: that drives it through the white of the eye.
                # Locate the authored closure on this model. The native mesh
                # receives progressive frames which activate only afterwards.
                levels=np.linspace(0.,1.,41);visibility=[]
                for level in levels:
                    intermediate=vertices+authored[k]*level
                    visibility.append(float((depths(surface(intermediate),samples(intermediate[ids]))>-margin).sum())/visible)
                last_visible=max((i for i,v in enumerate(visibility) if v>.01),default=-1)
                start=float(min(.975,levels[min(last_visible+1,40)]))
                item=dict(channel=name,closed=True,visible_ratio=ratio,retract=amount,closed_scale=scale,pivot_contraction=fallback,before=before,after=loss(amount,scale),margin=margin,
                          correction_start=start,authored_visibility=visibility,
                          eye_vertices=len(ids),weight_range=[float(influence.min()),float(influence.max())])
                cache[key]=dict(item)
            if item.get('closed'):
                amount=item['retract'];scale=item.get('closed_scale',1.);effective=np.where(weights[:,side]>.01,weights[:,side],0.)
                deltas[k]+=((pose-pivots[side])*(scale-1)-np.array([0.,0.,amount]))*effective[:,None]
                item['eye']='L' if side==0 else 'R';rows.append(item)
    return dict(method='per-source closed-eyelid clearance with visibility-gated progressive native frames',gaze_envelope_degrees=envelope,sampling='vertices with >1% eye influence, triangle centroids, and edge midpoints',gaze_skinning='source-weighted head/eye linear blend, sampled after skinning',channels=rows,neutral_changed=False)
