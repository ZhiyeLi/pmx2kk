"""Clip only the connected native neck surface to a level boundary."""
import copy
import numpy as np
from . import mesh_payload as mp
from .neck_surface import unit


def clip(body,worlds,points,triangles,removed,height):
    from .body_bridge import row,mix
    result=copy.deepcopy(body);vertices=list(body['vertices']);positions=list(points)
    aux={k:list(v) for k,v in body.get('aux',{}).items() if len(v)}
    skin=np.asarray(worlds)@body['binds'];vertex_skin=mp.skin(body,worlds);edges={};kept=[]
    def intersection(a,b):
        key=tuple(sorted((a,b)))
        if key in edges:return edges[key]
        t=float((height-points[a,1])/(points[b,1]-points[a,1]));t=np.clip(t,0,1)
        if t<1e-8:return a
        if t>1-1e-8:return b
        point=points[a]*(1-t)+points[b]*t;weights=mix(row(body['vertices'][a]),row(body['vertices'][b]),t)
        matrix=sum((skin[i]*w for i,w in weights.items()),np.zeros((4,4)))
        vertex=np.zeros((),dtype=mp.VERTEX);vertex['v'][:3]=np.linalg.solve(matrix,np.r_[point,1])[:3]
        normals=[unit(np.linalg.inv(vertex_skin[i,:3,:3]).T@body['vertices']['v'][i,3:6]) for i in (a,b)]
        vertex['v'][3:6]=unit(matrix[:3,:3].T@unit(normals[0]*(1-t)+normals[1]*t))
        vertex['v'][6:8]=body['vertices']['v'][a,6:8]*(1-t)+body['vertices']['v'][b,6:8]*t
        for j,(i,w) in enumerate(weights.items()):vertex['ids'][j]=i;vertex['weights'][j]=w
        index=len(vertices);vertices.append(vertex);positions.append(point);edges[key]=index
        for key,values in aux.items():values.append(np.asarray(values[a])*(1-t)+np.asarray(values[b])*t)
        return index
    for ti,tri in enumerate(triangles):
        if ti not in removed:kept.append(tri.tolist());continue
        polygon=[]
        for a,b in zip(tri,np.roll(tri,-1)):
            ina=points[a,1]<=height;inb=points[b,1]<=height
            if ina:polygon.append(int(a))
            if ina!=inb:polygon.append(intersection(int(a),int(b)))
        polygon=list(dict.fromkeys(polygon))
        for j in range(1,len(polygon)-1):kept.append([polygon[0],polygon[j],polygon[j+1]])
    result['vertices']=np.asarray(vertices,dtype=mp.VERTEX)
    if aux:result['aux']={k:np.asarray(v) for k,v in aux.items()}
    kept=np.asarray(kept,int);result['triangles'][0]=kept.ravel()
    return result,np.asarray(positions),kept
