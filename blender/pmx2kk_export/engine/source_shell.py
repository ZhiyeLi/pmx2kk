"""Inverse linear-blend skinning for an ABMX-fitted neutral body.

Author the desired PMX shell at uniform scale, then invert the weighted native
skin matrix per vertex. This avoids scaling already-normalized clothes twice.
"""
from mathutils import Matrix,Vector
from core import read_json

C=Matrix(((-1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1))) # Unity -> Blender
U=C.inverted()

class SourceShell:
    def __init__(self,profile,source,mapping,anchors,ends,head,deform_sources=None):
        self.runtime={b['name']:Matrix([b['matrix'][i:i+4] for i in range(0,16,4)]) for b in read_json(profile['target_rig_snapshot'])['bones']}
        self.bind={n:Matrix([v[i:i+4] for i in range(0,16,4)]) for n,v in profile['bind_matrices'].items()}
        self.skin={n:self.runtime[n]@self.bind[n].inverted() for n in self.bind if n in self.runtime}
        self.mapping=mapping;self.transforms={};self.head=head;self.scale=profile['uniform_source_scale'];self.max_error=0.
        self.torso_similarity=profile.get('torso_source_similarity',False);self.uniform_offset=Vector(profile.get('source_uniform_offset',[0,0,0]))
        for name,dest in mapping.items():
            h=U@Vector(source[name]['head']);t=self.runtime[dest].translation
            end=ends.get(dest);linear=Matrix.Identity(3)*self.scale
            if end and end in self.runtime:
                ep=source[anchors[end]]['head'] if end in anchors else source[name]['tail']
                a=U@Vector(ep)-h;b=self.runtime[end].translation-t
                if a.length>1e-6 and b.length>1e-6:linear=a.rotation_difference(b).to_matrix()*self.scale
            self.transforms[name]=(h,t,linear)

        for name,dest in mapping.items():
            if any(dest.startswith('cf_j_'+n) for n in ['hand_','thumb','index','middle','ring','little']):
                frame=profile.get('hand_fit',{}).get('frames',{}).get(dest[-1])
                if frame:
                    matrix=Matrix(frame);self.transforms[name]=(Vector((0,0,0)),matrix.translation,matrix.to_3x3())

        # One rigid neutral transform for a shoe, including toe-weighted vertices.
        # The native toe hinge relationship is retained for animation. Distinct neutral
        # translations here would fold the foot across mixed ankle/toe weights.
        for name,dest in mapping.items():
            if dest.startswith('cf_j_toes_'):
                self.transforms[name]=self.transforms[anchors['cf_j_foot_'+dest[-1]]]
        # The follower pivot can be slightly offset for PMX corrective skinning.
        # Once collapsed onto one native joint it must share the driver's neutral
        # transform; otherwise mixed control/follower weights split the surface.
        for name,driver in (deform_sources or {}).items():
            self.transforms[name]=self.transforms[driver]

    def desired_normal_matrix(self,ancestor):
        dest=self.mapping[ancestor]
        if dest=='cf_j_head':linear=C.to_3x3()@self.runtime['cf_s_head'].to_3x3()@U.to_3x3()@self.head['linear']
        elif self.torso_similarity and (dest in ['cf_j_hips','cf_j_waist01','cf_j_neck'] or dest.startswith(('cf_j_spine','cf_j_shoulder'))):linear=Matrix.Identity(3)*self.scale
        else:linear=C.to_3x3()@self.transforms[ancestor][2]@U.to_3x3()
        return linear.inverted().transposed()

    def normal_prebind(self,weights):
        matrix=Matrix(((0,0,0,0),)*4)
        for name,w in weights.items():matrix+=self.skin[name]*w
        return C.to_3x3()@matrix.to_3x3().transposed()@U.to_3x3()

    def desired(self,p,ancestor):
        if self.mapping[ancestor]=='cf_j_head':
            return C@(self.runtime['cf_s_head']@(U@(self.head['linear']@p+self.head['offset'])))
        dest=self.mapping[ancestor]
        if self.torso_similarity and (dest in ['cf_j_hips','cf_j_waist01','cf_j_neck'] or dest.startswith(('cf_j_spine','cf_j_shoulder'))):
            return C@((U@p)*self.scale+self.uniform_offset)
        h,t,linear=self.transforms[ancestor]
        return C@(t+linear@(U@p-h))

    def bake(self,desired,weights):
        matrix=Matrix(((0,0,0,0),)*4)
        for name,w in weights.items():matrix+=self.skin[name]*w
        if abs(matrix.determinant())<1e-8:raise ValueError('Singular weighted bind matrix')
        target=U@desired;point=matrix.inverted()@target
        self.max_error=max(self.max_error,(matrix@point-target).length)
        return C@point

    def preview(self,bodyarm,headarm,hairarm):
        inverse=bodyarm.matrix_world.inverted()
        desired={}
        for bone in bodyarm.data.bones:
            if bone.name in self.skin:
                desired[bone.name]=inverse@C@self.skin[bone.name]@U@bodyarm.matrix_world@bone.matrix_local
            else:
                parent=bone.parent
                desired[bone.name]=(desired[parent.name]@parent.matrix_local.inverted()@bone.matrix_local) if parent and parent.name in desired else bone.matrix_local.copy()
        for pb in bodyarm.pose.bones:
            kwargs={}
            if pb.parent:
                kwargs=dict(parent_matrix=desired[pb.parent.name],parent_matrix_local=pb.parent.bone.matrix_local)
            pb.matrix_basis=pb.bone.convert_local_to_pose(desired[pb.name],pb.bone.matrix_local,invert=True,**kwargs)
        for arm in [headarm,hairarm]:arm.matrix_world=C@self.runtime['cf_s_head']@U@arm.matrix_world
