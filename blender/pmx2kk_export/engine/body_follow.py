"""Graft native bust/buttock secondary weights onto torso clothing only.
Only the current calibrated body supplies weights; no actor-specific bone recipes.
"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from body_fit import native_masks
from body_response import DenseBodyModel
from core import read_json


def family(name):
    for side in ['L','R']:
        if name.endswith('_'+side):
            if any(x in name for x in ['arm','hand','thumb','index','middle','ring','little']):return 'arm_'+side
            if any(x in name for x in ['thigh','leg','foot','toes']):return 'leg_'+side
    return 'torso'

class BodyFollow:
    def __init__(self,profile,allowed):
        env=read_json(profile['environment']);self.model=DenseBodyModel(env['body_response'],env['body_baseline']);m=self.model
        from body_motion import apply_rest
        apply_rest(m,profile)
        mods={v['bone']:{k:x for k,x in v.items() if k!='bone'} for v in profile['modifiers']}
        self.points=m.mesh(profile['body_parameters'],mods);self.names=[m.names[i] for i in m.body_bones]
        self.remap={}
        for original in self.names:
            name=original;seen=set()
            secondary='bust' in original or 'siri' in original
            while (name not in allowed or secondary and not name.startswith('cf_j_')) and name in m.rows and name not in seen:seen.add(name);name=m.rows[name]['parent']
            if name not in allowed:raise ValueError('No clothing-compatible native ancestor for '+original)
            self.remap[original]=name
        groups=np.array([family(n) for n in native_masks(m)]);self.trees={};self.triangles={}
        for group in set(groups):
            strength=((groups==group)[m.indices]*m.weights).sum(1);tri=m.triangles[strength[m.triangles].mean(1)>.5]
            if len(tri):self.trees[group]=BVHTree.FromPolygons(self.points.tolist(),tri.tolist(),all_triangles=True);self.triangles[group]=tri
        self.reach=float(np.ptp(self.points[:,1])*.06);self.stats=dict(vertices=0,native_surface_transferred=0,bust_vertices=0,buttock_vertices=0,maximum_distance=0.,compatible_ancestor_mapping={a:b for a,b in self.remap.items() if a!=b})
    def weights(self,point,row):
        self.stats['vertices']+=1
        # Source fingers, elbows, axilla, legs and neck must retain authored skinning.
        # Only graft native secondary body motion onto unambiguous torso clothing.
        if any(family(n)!='torso' or n in ['cf_j_neck','cf_j_head','cf_s_head'] for n,w in row.items() if w>1e-6):return row
        tree=self.trees.get('torso')
        if tree is None:return row
        q=Vector((-point.x,point.z,-point.y));hit=tree.find_nearest(q)
        if hit[0] is None:return row
        nearest,normal,index,distance=hit;ids=self.triangles['torso'][index];a,b,c=self.points[ids];v0=b-a;v1=c-a;v2=np.array(nearest)-a
        d00=v0@v0;d01=v0@v1;d11=v1@v1;den=d00*d11-d01*d01
        if abs(den)<1e-18:return row
        u=(d11*(v2@v0)-d01*(v2@v1))/den;v=(d00*(v2@v1)-d01*(v2@v0))/den;bary=np.maximum([1-u-v,u,v],0);bary/=sum(bary)
        blend=float(np.exp(-(distance/self.reach)**2));secondary={}
        for i,factor in zip(ids,bary):
            for bone,w in zip(self.model.indices[i],self.model.weights[i]):
                name=self.remap[self.names[bone]]
                if w>0 and ('bust' in name or 'siri' in name):secondary[name]=secondary.get(name,0.)+float(w*factor*blend)
        amount=sum(secondary.values())
        if amount<.01:return row
        weights={n:w*(1-amount) for n,w in row.items()}
        for n,w in secondary.items():weights[n]=weights.get(n,0.)+w
        selected=sorted(weights.items(),key=lambda r:-r[1])[:4];total=sum(w for n,w in selected);out={n:w/total for n,w in selected if w>1e-8}
        self.stats['native_surface_transferred']+=1;self.stats['bust_vertices']+=int(any('bust' in n and w>.01 for n,w in out.items()));self.stats['buttock_vertices']+=int(any('siri' in n and w>.01 for n,w in out.items()));self.stats['maximum_distance']=max(self.stats['maximum_distance'],float(distance))
        return out

    def smooth(self,obj,points,primary,rows):
        """Regularize only grafted secondary weights on the authored surface.

        Preserve original arm/leg/neck weights. Consolidating shape bones onto
        their animated joint avoids abrupt four-influence truncation at seams.
        """
        names=sorted({n for row in rows for n in row if 'bust' in n or 'siri' in n})
        if not names:return rows
        eligible=np.array([not any(family(n)!='torso' or n in ['cf_j_neck','cf_j_head','cf_s_head'] for n,w in row.items() if w>1e-6) for row in primary])
        values=np.array([[row.get(n,0.) for n in names] for row in rows]);p=np.array(points);edges=np.array([e.vertices[:] for e in obj.data.edges],dtype=int)
        if not len(edges):return rows
        edges=edges[eligible[edges].all(1)]
        if not len(edges):return rows
        radius=self.reach*.18;length=np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1);factor=np.exp(-(length/max(radius,1e-8))**2)
        # Keep smoothing local in physical units, independently of model scale.
        for _ in range(8):
            total=np.ones(len(p));out=values.copy()
            for a,b in [(0,1),(1,0)]:
                np.add.at(total,edges[:,a],factor)
                np.add.at(out,edges[:,a],values[edges[:,b]]*factor[:,None])
            values=.35*values+.65*out/total[:,None]
        result=[]
        for i,row in enumerate(rows):
            if not eligible[i]:result.append(row);continue
            secondary={n:float(w) for n,w in zip(names,values[i]) if w>1e-7};amount=min(1.,sum(secondary.values()));new={n:w*(1-amount) for n,w in primary[i].items()}
            for n,w in secondary.items():new[n]=new.get(n,0.)+w
            selected=sorted(new.items(),key=lambda x:-x[1])[:4];total=sum(w for n,w in selected);result.append({n:w/total for n,w in selected if w>1e-8})
        self.stats['surface_smoothed_vertices']=self.stats.get('surface_smoothed_vertices',0)+int(eligible.sum())
        return result
