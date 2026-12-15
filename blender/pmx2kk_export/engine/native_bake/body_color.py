"""Sample source skin on its surface; all generated color belongs to the body."""
import heapq
import numpy as np

def linear(rgb):
    rgb=np.asarray(rgb,dtype=float)
    return np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)

def srgb(rgb):
    rgb=np.clip(rgb,0,1)
    return np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)

def sample(image,uv):
    """Bilinear Unity UV sampling, including the PNG vertical-axis convention."""
    a=np.asarray(image);h,w=a.shape[:2]
    uv=np.asarray(uv);x=np.clip(uv[...,0]*w-.5,0,w-1);y=np.clip((1-uv[...,1])*h-.5,0,h-1)
    x0=x.astype(int);y0=y.astype(int);x1=np.minimum(x0+1,w-1);y1=np.minimum(y0+1,h-1)
    u=(x-x0)[...,None];v=(y-y0)[...,None]
    return ((a[y0,x0]*(1-u)+a[y0,x1]*u)*(1-v)+(a[y1,x0]*(1-u)+a[y1,x1]*u)*v)/255.

def source_samples(face,parts,textures,cheeks):
    from PIL import Image
    points=face['vertices']['v'][:,:3];uv=face['vertices']['v'][:,6:8]
    skin_slots=[i+1 for i,p in enumerate(parts) if p['role']=='FACE']
    colors=np.zeros((len(points),4));count=np.zeros(len(points));triangles=[]
    for slot in skin_slots:
        tri=face['triangles'][slot].reshape(-1,3);ids=np.unique(tri)
        with Image.open(textures[slot]) as im:rgba=np.asarray(im.convert('RGBA'))
        colors[ids]+=sample(rgba,uv[ids]);count[ids]+=1;triangles.append(tri)
    colors/=np.maximum(count[:,None],1);tri=np.concatenate(triangles)
    centers=points[tri].mean(1);area=np.linalg.norm(np.cross(points[tri[:,1]]-points[tri[:,0]],points[tri[:,2]]-points[tri[:,0]]),axis=1)/2
    usable=(colors[tri,3].min(1)>.9)&(area>1e-12)
    width=np.ptp(points[np.unique(tri),0]);radius=width*.08
    seeds=[];samples=[];evidence=[]
    for cheek in cheeks:
        nearest=np.argmin(np.where(usable,np.linalg.norm(centers-cheek,axis=1),np.inf))
        if not usable[nearest]:raise ValueError('脸颊区域没有可采样的不透明皮肤面。请检查脸部材质分类、UV 和贴图 Alpha，排除透明特效材质后重新导出。')
        center=centers[nearest];d=np.linalg.norm(centers-center,axis=1)
        w=np.exp(-.5*(d/max(radius,1e-8))**2)*area*usable*(d<radius*2)
        # Each source material keeps its own UV island. No new face UV is made.
        c=linear(colors[tri,:3]).mean(1);mean=np.sum(c*w[:,None],axis=0)/w.sum()
        samples.append(mean);seeds.append(int(tri[nearest][np.argmin(np.linalg.norm(points[tri[nearest]]-center,axis=1))]))
        evidence.append(dict(native_anchor=cheek.tolist(),surface_center=center.tolist(),radius=float(radius),triangles=int((w>0).sum()),rgb=srgb(mean).tolist()))
    return tri,colors,np.mean(samples,axis=0),seeds,evidence

def boundary_trends(points,tri,colors,seeds,boundary):
    """Walk real skin edges from cheeks to the lower boundary, measuring color."""
    adj={}
    for row in tri:
        for a,b in zip(row,np.roll(row,-1)):
            d=float(np.linalg.norm(points[a]-points[b]));adj.setdefault(int(a),{})[int(b)]=d;adj.setdefault(int(b),{})[int(a)]=d
    # Material seams and recovered outfit skin retain distinct UV vertices.
    # Join their graph positions without welding or moving exported vertices.
    groups={}
    for i in np.unique(tri):groups.setdefault(tuple(np.round(points[i],5)),[]).append(int(i))
    for group in groups.values():
        for a,b in zip(group,group[1:]):
            d=float(np.linalg.norm(points[a]-points[b]));adj.setdefault(a,{})[b]=d;adj.setdefault(b,{})[a]=d
    dist=np.full(len(points),np.inf);prev=np.full(len(points),-1,int);queue=[]
    for seed in seeds:dist[seed]=0.;heapq.heappush(queue,(0.,seed))
    while queue:
        d,a=heapq.heappop(queue)
        if d>dist[a]:continue
        for b,length in adj.get(a,{}).items():
            if d+length<dist[b]:dist[b]=d+length;prev[b]=a;heapq.heappush(queue,(dist[b],b))
    slopes=[];paths=[]
    for end in boundary:
        path=[];v=int(end)
        while v>=0:path.append(v);v=prev[v]
        path=path[::-1]
        if not np.isfinite(dist[end]) or len(path)<2:
            slopes.append(np.zeros(3));paths.append(dict(vertex=int(end),reachable=False));continue
        tail=np.array(path[-max(2,int(len(path)*.4)):]);x=dist[tail];x=x-x.mean();c=linear(colors[tail,:3])
        slope=np.sum(x[:,None]*(c-c.mean(0)),axis=0)/max(float(x@x),1e-12)
        slopes.append(slope);paths.append(dict(vertex=int(end),reachable=True,length=float(dist[end]),path_vertices=len(path),cheek_rgb=colors[path[0],:3].tolist(),edge_rgb=colors[end,:3].tolist()))
    return np.array(slopes),paths

def brightest_skin(face,parts,textures,seeds=(),cheek_linear=None):
    """Bright source skin, excluding painted whites/blush on the same mesh."""
    from PIL import Image,ImageDraw,ImageFilter
    skin_tri=np.concatenate([face['triangles'][i+1].reshape(-1,3) for i,p in enumerate(parts) if p['role']=='FACE'])
    positions=face['vertices']['v'][:,:3];_,weld=np.unique(np.round(positions,5),axis=0,return_inverse=True)
    adj={}
    for row in weld[skin_tri]:
        for a in row:adj.setdefault(int(a),set()).update(map(int,row))
    connected=set();todo=[int(weld[i]) for i in seeds]
    while todo:
        v=todo.pop()
        if v in connected:continue
        connected.add(v);todo.extend(adj.get(v,set())-connected)
    best=None;count=0;evidence=None
    for slot,part in enumerate(parts,1):
        if part['role']!='FACE':continue
        with Image.open(textures[slot]) as image:rgba=np.asarray(image.convert('RGBA'))
        h,w=rgba.shape[:2];mask=Image.new('1',(w,h));draw=ImageDraw.Draw(mask)
        for tri in face['triangles'][slot].reshape(-1,3):
            if connected and not any(int(weld[v]) in connected for v in tri):continue
            uv=face['vertices']['v'][tri,6:8];xy=np.c_[uv[:,0]*w-.5,(1-uv[:,1])*h-.5]
            draw.polygon([tuple(p) for p in xy],fill=1)
        mask=mask.convert('L').filter(ImageFilter.MinFilter(3))
        valid=(np.asarray(mask)>0)&(rgba[:,:,3]>229);pixels=rgba[valid,:3]/255.;count+=len(pixels)
        if not len(pixels):continue
        rgb,details=representative_bright_skin(pixels)
        value=float(linear(rgb)@np.array([.2126,.7152,.0722]))
        if best is None or value>best:
            best=value;evidence=dict(method='supported bright skin hue on cheek-connected opaque UV coverage; reject painted whites/blush and isolated highlights',material_slot=slot,rgb=rgb.tolist(),linear_luminance=value,**details)
    if evidence is None:
        # A narrow or collapsed UV island can vanish under the 3x3 erosion.
        # Reuse only the already verified opaque surface samples, never pixels
        # outside the skin mask or a guessed default skin color.
        fallback=np.asarray(cheek_linear,dtype=float)
        if seeds and fallback.shape==(3,) and np.isfinite(fallback).all() and np.all((fallback>=0)&(fallback<=1)):
            return fallback,dict(method='opaque cheek surface',sampling_fallback='empty eroded UV mask',
                                 covered_opaque_pixels=0,rgb=srgb(fallback).tolist())
        raise ValueError('头部皮肤 UV 无有效样本，请检查脸部材质分类、UV 和贴图透明度')
    evidence['covered_opaque_pixels']=count
    return linear(evidence['rgb']),evidence


def representative_bright_skin(pixels):
    """Choose a well-supported bright skin color rather than one atlas texel.

    The input is restricted to the cheek-connected skin surface. Hue separates
    colored skin from painted whites without selecting a shadow just because
    its normalized RGB occupies the largest bin. No fixed skin color is used.
    """
    pixels=np.asarray(pixels,dtype=float)
    light=linear(pixels)@np.array([.2126,.7152,.0722])
    eligible=light>=max(float(light.max())*.3,1e-8)
    if not eligible.any():return np.median(pixels,axis=0),dict(skin_population=len(pixels),sampling_fallback='dark surface')
    colors=pixels[eligible];maximum=colors.max(1);delta=maximum-colors.min(1)
    saturation=delta/np.maximum(maximum,1e-8);hue=np.zeros(len(colors));dominant=colors.argmax(1)
    for channel,(a,b,offset) in enumerate(((1,2,0),(2,0,2),(0,1,4))):
        selected=dominant==channel
        hue[selected]=((colors[selected,a]-colors[selected,b])/np.maximum(delta[selected],1e-8)+offset)*60
    hue%=360;chromatic=saturation>=.03
    details={}
    if chromatic.sum()>=max(16,len(colors)*.01):
        counts=np.bincount((hue[chromatic]/10).astype(int),minlength=36)
        bin_id=int((counts+np.roll(counts,1)+np.roll(counts,-1)).argmax())
        distance=lambda a,b:abs((a-b+180)%360-180)
        near=chromatic&(distance(hue,bin_id*10+5)<=20)
        angles=np.deg2rad(hue[near]);center=float(np.rad2deg(np.arctan2(np.sin(angles).mean(),np.cos(angles).mean()))%360)
        minimum=max(.03,float(np.median(saturation[near]))*.25)
        selected=(distance(hue,center)<=15)&(saturation>=minimum)
        colors=colors[selected];details=dict(skin_hue_degrees=center,minimum_saturation=minimum)
    else:details=dict(sampling_fallback='achromatic source surface')
    values=linear(colors)@np.array([.2126,.7152,.0722])
    # A small bright tail supplies a stable highlight level without allowing a
    # single noisy/antialiased atlas pixel to tint the entire native surface.
    threshold=np.percentile(values,99.5);bright=colors[values>=threshold]
    return srgb(np.mean(linear(bright),axis=0)),dict(skin_population=len(colors),bright_population=len(bright),**details)

def gradient(bottom,top,end_slope,t):
    t=np.asarray(t)[...,None]
    # Smooth lower connection; retain the observed source edge trend with a
    # monotonic limiter, preventing out-of-gamut bands at short neck bridges.
    delta=top-bottom;slope=np.where(end_slope*delta>0,np.sign(delta)*np.minimum(abs(end_slope),3*abs(delta)),0)
    return (2*t**3-3*t**2+1)*bottom+(-2*t**3+3*t**2)*top+(t**3-t**2)*slope

def normalized_body(image,target,uv):
    image=np.asarray(image.convert('RGBA'));c=sample(image,uv)
    good=(c[:,3]>.9)&(c[:,:3].min(1)>.05)
    if not good.any():raise ValueError('原生身体皮肤颜色采样失败')
    base=np.median(linear(c[good,:3]),axis=0);gain=target/np.maximum(base,.001)
    rgb=srgb(linear(image[:,:,:3]/255.)*gain)
    result=np.concatenate([np.rint(rgb*255).astype(np.uint8),np.full((*rgb.shape[:2],1),255,np.uint8)],axis=2)
    return result,dict(source_rgb=srgb(base).tolist(),target_rgb=srgb(target).tolist(),linear_gain=gain.tolist())
