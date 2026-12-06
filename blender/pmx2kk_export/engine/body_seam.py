"""Keep native topology while the source head/neck is exported independently.

No collar reconstruction, boundary projection, UV borrowing or weight gradient.
The existing body proportion/rest fit is retained; joining the meshes is deferred.
"""
import numpy as np

def build(model,profile,geometry):
    n=len(model.base_vertices)
    return dict(schema=2,method='preserve source head; native neck connection deferred',
        vertex_count=n,changes=[],added=[],triangles=[],morph_anchors=[],
        kept_triangles=np.asarray(model.triangles).ravel().tolist(),
        bones=[model.names[i] for i in model.body_bones],
        bindposes=[np.asarray(b).ravel().tolist() for b in model.bind],
        source_boundary_vertices=0,partial_source_head=False,maximum_neck_change=0.,
        removed_faces=0,retained_faces=len(model.triangles),boundary=[],
        body_mask=[0.]*n,seam_y=0.,lower=0.,upper=0.,width=0.,
        existing_vertices_moved=0,connection_deferred=True)
