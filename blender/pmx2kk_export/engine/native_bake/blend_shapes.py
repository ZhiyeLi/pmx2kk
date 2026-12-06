"""Unity 5.6/2019 blend-shape channels with optional progressive frames."""
import zlib
import numpy as np


def serialize(mt, payload):
    old={c['name']:c for c in mt['m_Shapes']['channels']}
    vertices=[];shapes=[];channels=[];weights=[]
    xyz=lambda a:dict(zip('xyz',map(float,a)))
    for name,weight,endpoint in payload['shapes']:
        frames=payload.get('frames',{}).get(name,[(weight,endpoint)])
        # Validate the representation Unity will actually read. Distinct Python
        # doubles can become identical frame weights in the asset bundle.
        levels=[float(np.float32(w)) for w,d in frames]
        if not levels or not np.isfinite(levels).all() or levels[0]<=0 or any(a>=b for a,b in zip(levels,levels[1:])):
            raise ValueError('Non-increasing progressive shape weights: '+name)
        if levels[-1]!=float(np.float32(weight)) or not np.allclose(frames[-1][1],endpoint,atol=1e-7,rtol=0):
            raise ValueError('Progressive shape endpoint changed: '+name)
        channel=dict(old.get(name,dict(name=name,nameHash=zlib.crc32(name.encode()))))
        channel.update(frameIndex=len(shapes),frameCount=len(frames));channels.append(channel)
        for level,(_,delta) in zip(levels,frames):
            if delta.shape!=endpoint.shape or not np.isfinite(delta).all():raise ValueError('Invalid progressive shape: '+name)
            start=len(vertices)
            for vi in np.flatnonzero(np.sum(delta*delta,axis=1)>1e-18):
                vertices.append(dict(index=int(vi),vertex=xyz(delta[vi]),normal=xyz([0,0,0]),tangent=xyz([0,0,0])))
            shapes.append(dict(firstVertex=start,vertexCount=len(vertices)-start,hasNormals=False,hasTangents=False));weights.append(float(level))
    mt['m_Shapes'].update(vertices=vertices,shapes=shapes,channels=channels,fullWeights=weights)


def check_frames(expected, actual):
    wanted=expected.get('frames',{});loaded=actual.get('frames',{})
    if set(wanted)!=set(loaded):raise ValueError('渐进式闭眼通道在游戏载入后丢失')
    error=0.;count=0
    for name,frames in wanted.items():
        other=loaded[name]
        if len(frames)!=len(other):raise ValueError('渐进式闭眼关键帧数量发生变化：'+name)
        for (w,d),(ow,od) in zip(frames,other):
            if abs(w-ow)>1e-4 or d.shape!=od.shape:raise ValueError('渐进式闭眼关键帧格式变化：'+name)
            error=max(error,float(np.abs(d-od).max()));count+=1
    if not np.isfinite(error) or error>1e-6:raise ValueError('渐进式闭眼位移被改写')
    return dict(channels=len(wanted),frames=count,max_component_error_m=error)
