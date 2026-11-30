"""Carry current PMX physical chains into a portable runtime descriptor.
Geometry stays in the existing FBX; runtime resolves exported vertex positions.
"""
import importlib.util,re,math
from pathlib import Path
from mathutils import Vector
from mathutils.kdtree import KDTree
from core import write_json

def valid_reference(index,count):
    return isinstance(index,int) and 0<=index<count

class SourcePhysics:
    def __init__(self,recipe,report,head,shell):
        self.recipe=recipe;self.report=report;self.head=head;self.shell=shell;self.source={b['name']:b for b in report['bones']};self.nodes={};self.samples={};self.parts=[];self.absorbed=[];self.unsupported=[]
        if recipe.get('source_kind')=='BLENDER_SCENE':
            from scene_input import physics
            raw=physics(recipe['source'])
        else:
            spec=importlib.util.spec_from_file_location('pmx2kk_physics_reader',str(Path(recipe['mmd'])/'core/pmx/__init__.py'));reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader);raw=reader.load(recipe['source'])
        lookup={}
        for bone in report['bones']:
            for n in [bone['name'],bone.get('original',''),bone.get('english','')]:
                if n:lookup[n]=bone['name']
        self.rigids={};self.bend_limits={};self.joint_links=[];self.unbound_rigids=[i for i,r in enumerate(raw.rigids) if not valid_reference(r.bone,len(raw.bones))]
        # PMX angular ranges become a conservative scalar cone in KK. This is
        # not a full six-axis PMX spring solver, but prevents unbounded flips.
        for joint in raw.joints:
            src=getattr(joint,'src_rigid',None);dst=joint.dest_rigid
            if valid_reference(src,len(raw.rigids)) and valid_reference(dst,len(raw.rigids)):
                a,b=raw.rigids[src].bone,raw.rigids[dst].bone
                if valid_reference(a,len(raw.bones)) and valid_reference(b,len(raw.bones)):
                    a=lookup.get(raw.bones[a].name,lookup.get(raw.bones[a].name_e));b=lookup.get(raw.bones[b].name,lookup.get(raw.bones[b].name_e))
                    if a and b and a!=b:self.joint_links.append((a,b))
            idx=joint.dest_rigid
            if not valid_reference(idx,len(raw.rigids)):continue
            rb=raw.rigids[idx]
            if not valid_reference(rb.bone,len(raw.bones)):continue
            bone=raw.bones[rb.bone];name=lookup.get(bone.name,lookup.get(bone.name_e))
            if name is None:continue
            angle=min(math.pi,math.sqrt(sum(max(abs(a),abs(b))**2 for a,b in zip(joint.minimum_rotation,joint.maximum_rotation))))
            # Multiple joints may link cloth laterally; retain the least restrictive
            # cone, so a cross-link does not lock the longitudinal bone chain.
            self.bend_limits[name]=max(self.bend_limits.get(name,0.),angle)
        for rigid in raw.rigids:
            if rigid.mode==0 or not valid_reference(rigid.bone,len(raw.bones)):continue
            b=raw.bones[rigid.bone];name=lookup.get(b.name,lookup.get(b.name_e))
            if name is None or name in shell.mapping:continue
            if re.search(r'胸|乳|尻|bust|breast|butt',name,re.I):self.absorbed.append(name);continue
            self.rigids[name]=rigid
        self.enabled=recipe['settings'].get('hair_physics')=='AUTO'
    def ancestor(self,name):
        seen=set()
        while name not in self.shell.mapping and name in self.source and name not in seen:seen.add(name);name=self.source[name]['parent']
        return name if name in self.shell.mapping else None
    def dynamic(self,name):
        seen=set()
        while name in self.source and name not in seen and name not in self.shell.mapping:
            if name in self.rigids:return name
            seen.add(name);name=self.source[name]['parent']
        return None
    def node(self,name,kind):
        key=kind+':'+name
        if key in self.nodes:return key
        bone=self.source[name];parent=bone['parent'];ancestor=self.ancestor(name)
        if ancestor is None:
            self.unsupported.append(name);return None
        while parent in self.source and parent not in self.rigids and parent not in self.shell.mapping:parent=self.source[parent]['parent']
        parent_key=self.node(parent,kind) if parent in self.rigids else ''
        point=Vector(bone['head']);root=Vector(self.source[bone['parent']]['head']) if bone['parent'] in self.source else point
        if kind=='hair':
            transform=lambda x:self.head['linear']@x+self.head['offset'];anchor='cf_s_head'
            q=transform(point);fixed=transform(root);tail=transform(Vector(bone['tail']))
        else:
            transform=lambda x:self.shell.desired(x,ancestor);anchor=self.shell.mapping[ancestor]
            q=transform(point);fixed=transform(root);tail=transform(Vector(bone['tail']))
            # Store an anchor-local point, so setup also works in an animated pose.
            from source_shell import C,U
            inverse=self.shell.runtime[anchor].inverted()
            q=C@(inverse@(U@q));fixed=C@(inverse@(U@fixed));tail=C@(inverse@(U@tail))
        unity=lambda v:[-v.x,v.z,-v.y]
        radius=max(.001,min(abs(self.rigids[name].size[0])*self.recipe['settings']['import_scale']*self.shell.scale,.02))
        self.nodes[key]=dict(key=key,parent=parent_key,anchor=anchor,position=unity(q),fixed=unity(fixed),tail=unity(tail),space='head' if kind=='hair' else 'character',radius=radius,bend_limit=self.bend_limits.get(name,-1.))
        return key
    def capture(self,kind,obj,coords):
        if not self.enabled:return
        groups=[g.name for g in obj.vertex_groups];samples=self.samples.setdefault(kind,[])
        for v,point in zip(obj.data.vertices,coords):
            row={};replaced={}
            for g in v.groups:
                name=self.dynamic(groups[g.group])
                if name is None or g.weight<1e-8:continue
                key=self.node(name,kind)
                if key:
                    row[key]=row.get(key,0)+g.weight
                    target='cf_J_hairF_top' if kind=='hair' else self.shell.mapping[self.ancestor(groups[g.group])]
                    replaced[target]=replaced.get(target,0)+g.weight
            samples.append((point.copy(),row,replaced))
    def finalize(self,kind,obj):
        if not self.enabled:return
        samples=self.samples.get(kind,[])
        if not samples:return
        tree=KDTree(len(samples))
        for i,(point,row,replaced) in enumerate(samples):tree.insert(point,i)
        tree.balance();vertices=[];maximum=0.
        for vertex in obj.data.vertices:
            # Export may duplicate UV vertices; the coordinate lookup remains invariant.
            point=obj.matrix_world@vertex.co;_,idx,d=tree.find(point);maximum=max(maximum,d);row=samples[idx][1]
            if not row:continue
            selected=sorted(row.items(),key=lambda p:-p[1])[:4];total=sum(w for _,w in selected)
            if total>1:selected=[(n,w/total) for n,w in selected]
            vertices.append(dict(position=[-point.x,point.z,-point.y],bones=[n for n,w in selected],weights=[w for n,w in selected],replaced_bones=list(samples[idx][2]),replaced_weights=list(samples[idx][2].values())))
        self.parts.append(dict(kind=kind,vertices=vertices,maximum_resample_distance=maximum,mesh_vertices=len(obj.data.vertices)))
    def finish(self,job):
        used={n for part in self.parts for row in part['vertices'] for n in row['bones']};pending=list(used)
        while pending:
            n=pending.pop();parent=self.nodes[n]['parent']
            if parent and parent not in used:used.add(parent);pending.append(parent)
        unexported=sorted(set(self.rigids)-{key.split(':',1)[1] for key in used})
        links=[dict(a=kind+':'+a,b=kind+':'+b) for kind in ['hair','outfit'] for a,b in self.joint_links if kind+':'+a in used and kind+':'+b in used]
        data=dict(unbound_rigid_bodies=self.unbound_rigids,unmapped_dynamic_bones=sorted(set(self.unsupported)),dynamic_bones_without_exported_vertices=unexported,schema=1,version='0.3.16',enabled=self.enabled,nodes=[v for k,v in self.nodes.items() if k in used],parts=self.parts,native_body_physics_bones=self.absorbed,method='source chains and joint endpoints / shared source nodes / native KK DynamicBone contacts / attachment-frame inertia with measured drive budgets and critically damped response / parent-local secondary-motion smoothing',unsupported='PMX six-axis springs and cloth self-collision are not reproduced. Native skin references follow the animated body directly. Only generated secondary-bone local poses are smoothed; extreme poses can stretch or fold cloth. Rigid islands without chains are reported separately.')
        data['links']=links
        write_json(job/'source-physics.json',data)
        return data
