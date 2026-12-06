"""Continue native skin shading underneath a body-owned color transition."""
import copy
import numpy as np
from .neck_surface import ring_parameters


def native_base(body,patch,p,proof):
    result=copy.deepcopy(body);base=copy.deepcopy(patch);lower=p['lower']
    params,_=ring_parameters(p['points'][lower],p['points'][lower].mean(0))
    if proof['boundary_parameterization']!='azimuth':
        from .body_bridge import parameters
        params=parameters(p['points'][lower])
    width=proof['atlas_size'][1]
    s=(base['vertices']['v'][:,6]*width-.5)/(width-1)
    s=(s+proof['lower_phase_turns'])%1
    segment=np.clip(np.searchsorted(params,s,side='right')-1,0,len(lower)-1)
    fraction=(s-params[segment])/np.maximum(params[segment+1]-params[segment],1e-12)
    def extend(values):
        a=values[lower[segment]];b=values[lower[(segment+1)%len(lower)]]
        return a*(1-fraction[:,None])+b*fraction[:,None]
    base['vertices']['v'][:,6:8]=extend(body['vertices']['v'][:,6:8])
    count=len(body['vertices']);result['vertices']=np.concatenate([body['vertices'],base['vertices']])
    result['triangles'][0]=np.r_[body['triangles'][0],patch['triangles'][0]+count]
    result['aux']={k:np.concatenate([v,extend(v)]) for k,v in body.get('aux',{}).items() if len(v)}
    proof['native_lighting_bridge_vertices']=len(base['vertices'])
    proof['lighting_transition']='native body material beneath alpha-feathered source-color layer; no runtime script'
    return result


def color_layer(atlas):
    result=atlas.copy();t=np.linspace(1,0,len(atlas));alpha=t*t*(3-2*t)
    result[:,:,3]=np.rint(alpha[:,None]*255).astype(np.uint8)
    return result


def transition_shader_tree(tree,name):
    """Use the bundled RGBA UI program with ordinary 3D depth testing.

    Unlit/Texture forces opaque output on some KK builds. UI/Default preserves
    sampled alpha in both engines. Older UI programs clip unconditionally, so
    expose their normally Canvas-owned uniforms as serialized properties.
    """
    tree=copy.deepcopy(tree);parsed=tree['m_ParsedForm'];parsed['m_Name']=name
    props=parsed['m_PropInfo']['m_Props']
    for name,values in [('_ClipRect',(-1e6,-1e6,1e6,1e6)),('_TextureSampleAdd',(0,0,0,0))]:
        prop=copy.deepcopy(next(p for p in props if p['m_Name']=='_Color'))
        prop.update(m_Name=name,m_Description=name,m_Type=1,m_Flags=1)
        prop.update({f'm_DefValue[{i}]':float(v) for i,v in enumerate(values)})
        props.append(prop)
    for sub in parsed['m_SubShaders']:
        sub['m_Tags']['tags']=[('RenderType','Transparent'),('Queue','Transparent'),('IgnoreProjector','True')]
        for render_pass in sub['m_Passes']:
            state=render_pass['m_State'];blend=state['rtBlend0']
            for key,value in [('srcBlend',5.),('destBlend',10.),('srcBlendAlpha',1.),('destBlendAlpha',10.)]:blend[key]['val']=value
            state['zTest'].update(val=4.,name='<noninit>');state['zWrite'].update(val=0.,name='<noninit>')
            state['culling'].update(val=2.,name='<noninit>');state['offsetFactor']['val']=-1.;state['offsetUnits']['val']=-1.
            state['m_Tags']['tags']=[('RenderType','Transparent')]
    return tree
