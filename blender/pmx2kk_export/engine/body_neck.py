"""Fit the native neck locally, then compensate the source head's local frame.

The native body's top ring is weighted to cf_s_head. Source-head normalization
must not leave that ring behind or use jaw sections as whole-body constraints.
"""
import numpy as np
from body_fit import fast_section,native_masks
from body_sections import definitions,frame
from facefit import boundary_components


def _face_projection(points,vertices,triangles):
    q=vertices[triangles];a=q[:,0][:,[0,2]];b=q[:,1][:,[0,2]];c=q[:,2][:,[0,2]];ab=b-a;ac=c-a;det=ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0];valid=abs(det)>1e-12;safe=np.where(valid,det,1.);out=[]
    for point in points:
        uv=point[[0,2]]-a;u=(uv[:,0]*ac[:,1]-uv[:,1]*ac[:,0])/safe;v=(ab[:,0]*uv[:,1]-ab[:,1]*uv[:,0])/safe;hit=valid&(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)
        if hit.any():
            y=q[:,0,1]+u*(q[:,1,1]-q[:,0,1])+v*(q[:,2,1]-q[:,0,1]);out.append([point[0],float(y[hit].min()),point[2]])
        else:
            candidates=[];distance=[]
            for i,j in [(0,1),(1,2),(2,0)]:
                edge=q[:,j]-q[:,i];d=edge[:,[0,2]];t=np.clip(((point[[0,2]]-q[:,i][:,[0,2]])*d).sum(1)/np.maximum((d*d).sum(1),1e-20),0,1);x=q[:,i]+edge*t[:,None];candidates.extend(x);distance.extend(((x[:,[0,2]]-point[[0,2]])**2).sum(1))
            out.append(candidates[int(np.argmin(distance))])
    return np.array(out)


def fit_neck(model,profile,geometry,sections):
    values=np.array(profile['body_parameters']);base={m['bone']:{k:v for k,v in m.items() if k!='bone'} for m in profile['modifiers']};world=model.pose(values,base);old_anchor=world[model.ids['cf_s_head']].copy();points={n:world[i,:3,3] for n,i in model.ids.items()};neck=points['cf_j_neck'];head=points['cf_j_head'];length=np.linalg.norm(head-neck);scale=profile['uniform_source_scale'];offset=np.array(profile['source_uniform_offset']);source=geometry['vertices']*scale+offset;face_tri=geometry['triangles'][geometry['face_triangles']];face_ids=np.unique(face_tri);face=source[face_ids]
    native=model.mesh(values,base);loops=boundary_components(native,model.triangles.tolist());candidates=[ids for ids in loops if native[ids,1].mean()>neck[1] and abs(native[ids,0].mean()-neck[0])<length]
    if not candidates:raise ValueError('Native neck boundary cannot be identified')
    ring=min(candidates,key=lambda ids:np.linalg.norm(native[ids].mean(0)-head));ring=np.unique(np.unique(np.round(native[ring],6),axis=0,return_index=True)[1]);all_candidates=min(candidates,key=lambda ids:np.linalg.norm(native[ids].mean(0)-head));ring=all_candidates[ring];cap=native[ring];diameter=max(np.ptp(cap[:,0]),np.ptp(cap[:,2]),.02)
    source_loops=boundary_components(source,face_tri.tolist());openings=[]
    for ids in source_loops:
        q=source[ids];lo=q.min(0);hi=q.max(0);c=q.mean(0)
        if len(ids)>=8 and lo[0]<neck[0]<hi[0] and lo[2]<neck[2]<hi[2] and neck[1]-.2*length<c[1]<head[1]+.2*length and np.ptp(q[:,1])<length:openings.append(ids)
    target_cap=None;partial_contact=False;target_mask=np.ones(len(ring),bool)
    if openings:
        ids=min(openings,key=lambda ids:source[ids,1].mean());q=source[ids];center=q.mean(0);angles=np.arctan2(q[:,2]-center[2],q[:,0]-center[0]);order=np.argsort(angles);a=angles[order];q=q[order];ca=np.arctan2(cap[:,2]-cap[:,2].mean(),cap[:,0]-cap[:,0].mean());target_cap=np.column_stack([np.interp(ca,a,q[:,k],period=2*np.pi) for k in range(3)]);target_cap[:,[0,2]]=center[[0,2]]+(target_cap[:,[0,2]]-center[[0,2]])*1.02;target_cap[:,1]+=max(np.ptp(q[:,0]),np.ptp(q[:,2]))*.06
        lower_face=float(q[:,1].min())
    else:
        central=face[(abs(face[:,0]-neck[0])<diameter*.6)&(abs(face[:,2]-neck[2])<diameter*.8)];lower_face=float(central[:,1].min()) if len(central) else float(face[:,1].min())
    if target_cap is None:
        partial=[]
        for ids in source_loops:
            q=source[ids];lo=q.min(0);hi=q.max(0)
            if lo[0]<neck[0]<hi[0] and hi[1]-lo[1]>length and lo[1]<head[1]+length*.3 and lo[2]<cap[:,2].mean()+diameter*.25:partial.append(ids)
        if partial:
            ids=min(partial,key=lambda ids:source[ids,1].min());q=source[ids];lower_face=float(q[:,1].min());arc=q[q[:,1]<lower_face+diameter*.5];arc=np.unique(np.round(arc,7),axis=0)
            if len(arc)>=3:
                # The open back of a face shell is not a closed neck loop. Its
                # lower arc is the supported contact for the front native neck.
                order=np.lexsort((arc[:,1],arc[:,0]));arc=arc[order];_,idx=np.unique(np.round(arc[:,0],6),return_index=True);arc=arc[idx];target_cap=cap.copy();target_cap[:,1]=np.interp(cap[:,0],arc[:,0],arc[:,1])+diameter*.04;target_cap[:,2]=np.interp(cap[:,0],arc[:,0],arc[:,2])+diameter*.04;target_mask=cap[:,2]>=np.median(cap[:,2]);partial_contact=True
    projected_initial=_face_projection(cap,source,face_tri);contact=(np.linalg.norm(projected_initial[:,[0,2]]-cap[:,[0,2]],axis=1)<diameter*.025)&(projected_initial[:,1]<head[1]+length*.45)&(projected_initial[:,1]>neck[1]-length*.3)
    defs={r['name']:r for r in definitions(points)};groups=native_masks(model);targets=[]
    for row in sections:
        if not row['name'].startswith('neck_') or row['geometry'] is None:continue
        d=defs[row['name']];center=d['a']+(d['b']-d['a'])*d['fraction']
        # The source head itself supplies the upper section. Do not fit a second
        # native neck through the jaw or an authored source neck.
        if center[1]>=lower_face-.001:continue
        axis,u,v=frame(d['a'],d['b'],True);group=np.array([n in d['bones'] for n in groups]);strength=(group[model.indices]*model.weights).sum(1);tri=model.triangles[strength[model.triangles].mean(1)>.4];target=np.array([row['geometry']['width'],row['geometry']['depth']])*scale
        if fast_section(native,tri,center,axis,u,v) is not None:targets.append(dict(name=row['name'],center=center,axis=axis,u=u,v=v,tri=tri,target=target,evidence=row['evidence']))
    # Native neck width/depth, local neck radial scales, a uniform head-ring scale and
    # translations. No limb or waist parameter participates in this solve.
    # Uniform head-ring scaling commutes with native eye rotations. Independent
    # axis scaling here would deform the eye's gaze frame even after a neutral
    # mesh counter-transform. Keep the established eye rotation metric intact.
    x=np.zeros(8);lower=np.r_[[-.5,-.5],np.full(3,np.log(.5)),np.full(3,-1.5)];upper=np.r_[[.5,.5],np.full(3,np.log(2)),np.full(3,1.5)]
    def decode(x):
        v=values.copy();v[2:4]+=(x[:2]);mods={k:dict(z) for k,z in base.items()}
        for bone,indices,axes in [('cf_s_neck',[2,3],[0,2]),('cf_s_head',[4,4,4],[0,1,2])]:
            m=dict(mods.get(bone,{}));s=np.array(m.get('scale',[1.,1.,1.]));s[axes]*=np.exp(x[indices]);m['scale']=s.tolist();mods[bone]=m
        m=mods['cf_s_head'];m['position']=(np.array(m.get('position',[0,0,0]))+x[5:]*length).tolist();return v,mods
    def residual(x):
        v,m=decode(x);mesh=model.mesh(v,m);r=[]
        for item in targets:
            a=fast_section(mesh,item['tri'],item['center'],item['axis'],item['u'],item['v']);error=np.log(np.maximum(a if a is not None else item['target']*3,1e-6)/item['target']);error=np.maximum(error,0) if item['evidence']=='clothed envelope' else error;r.extend(error*(1 if item['evidence']=='skin material' else .45))
        cap=mesh[ring]
        if target_cap is not None:
            error=(cap-target_cap)/diameter;error[:,1]=np.minimum(error[:,1],0);r.extend((error[target_mask]*.8).ravel())
        else:
            projected=_face_projection(cap,source,face_tri);error=(cap-projected)/diameter;error[:,1]=np.minimum((cap[:,1]-projected[:,1]-.0015)/diameter,0);r.extend((error[contact]*.8).ravel())
        return np.r_[r,x[:2]*.04,x[2:5]*.06,x[5:]*.025]
    history=[]
    for iteration in range(30):
        r=residual(x);loss=float(r@r);history.append(loss);jac=np.column_stack([(residual(x+np.eye(len(x))[i]*.001)-r)/.001 for i in range(len(x))]);step=np.linalg.solve(jac.T@jac+np.eye(len(x))*.002,-jac.T@r);accepted=False
        for alpha in [1,.5,.25,.125,.0625]:
            trial=np.clip(x+alpha*step,lower,upper);rr=residual(trial)
            if rr@rr<loss:x=trial;accepted=True;break
        if not accepted or np.linalg.norm(alpha*step)<1e-4:break
    values,mods=decode(x);new_anchor=model.pose(values,mods)[model.ids['cf_s_head']];correction=np.linalg.inv(new_anchor)@old_anchor;U=np.array([[-1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1.]])
    profile['body_parameters']=values.tolist();profile['modifiers']=[dict(bone=k,**v) for k,v in mods.items()];profile['head_normalization_correction']=(U.T@correction@U).tolist();result=model.mesh(values,mods)[ring];projection=_face_projection(result,source,face_tri);gap=np.maximum(projection[:,1]+.0015-result[:,1],0)[contact]
    profile['neck_fit']=dict(method='local native head-ring and neck fit / source head frame counter-transform',mode='partial source head lower boundary' if partial_contact else 'authored source neck boundary' if target_cap is not None else 'source face surface contact',loss_history=history,source_head_world_geometry_preserved=True,body_controls_unchanged_except_neck=True,observed_sections=[r['name'] for r in targets],native_controls=[2,3],ring_vertices=ring.tolist(),ring_before=cap.tolist(),ring_after=result.tolist(),target_ring=target_cap.tolist() if target_cap is not None else None,maximum_boundary_distance=float(np.linalg.norm(result-target_cap,axis=1).max()) if target_cap is not None else None,maximum_vertical_contact_gap=float(np.maximum(target_cap[target_mask,1]-result[target_mask,1],0).max()) if partial_contact else float(gap.max()) if target_cap is None and len(gap) else None,contact_observed_vertices=int(target_mask.sum()) if target_cap is not None else int(contact.sum()),missing_source_surface_vertices=int((~target_mask).sum()) if target_cap is not None else int((~contact).sum()),contact_vertex_mask=(target_mask if target_cap is not None else contact).tolist(),maximum_opening_underlap=float(np.maximum(target_cap[target_mask,1]-result[target_mask,1],0).max()) if target_cap is not None else None,maximum_contact_horizontal_error=float(np.linalg.norm((result-target_cap)[target_mask][:,[0,2]],axis=1).max()) if target_cap is not None else None,source_face_lower_neck_y=lower_face,manual_review='Check neck contact, missing rear skin (often hidden by hair) and skin texture/color transitions; source and native meshes retain independent topology.')
    return profile
