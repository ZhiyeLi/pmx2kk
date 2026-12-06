"""Reject extra neck faces, UV changes and albedo changes before delivery."""
import hashlib
import numpy as np

def geometry(original,actual):
    if len(original['vertices'])!=len(actual['vertices']):
        raise ValueError('原始头模顶点数量发生变化，禁止补颈面或删除原始头颈')
    if len(original['triangles'])!=len(actual['triangles']) or any(
            not np.array_equal(a,b) for a,b in zip(original['triangles'],actual['triangles'])):
        raise ValueError('原始头模三角面或材质分区发生变化')
    delta=float(np.abs(original['vertices']['v'][:,6:8]-actual['vertices']['v'][:,6:8]).max())
    if not np.isfinite(delta) or delta>1e-6:raise ValueError('原始头颈 UV 发生变化')
    return dict(vertices=len(actual['vertices']),added_vertices=0,
                triangles=sum(len(t)//3 for t in actual['triangles']),uv_max_error=delta)

def textures(bundle_bytes,mesh_name,paths):
    import UnityPy
    from PIL import Image
    env=UnityPy.load(bundle_bytes)
    renderers=[o.read() for o in env.objects if o.type.name=='SkinnedMeshRenderer'
               and o.read().m_Mesh and o.read().m_Mesh.read().m_Name==mesh_name]
    if len(renderers)!=1:raise ValueError('不能唯一定位待校验的原始头模')
    materials=renderers[0].m_Materials
    if len(materials)!=len(paths):raise ValueError('头模材质数量变化')
    rows=[]
    for i,(material,path) in enumerate(zip(materials,paths)):
        if not path:raise ValueError('源头模贴图缺失')
        slots=[s for n,s in material.read().m_SavedProperties.m_TexEnvs if n=='_MainTex']
        if len(slots)!=1 or not slots[0].m_Texture:raise ValueError('头模缺少 MainTex')
        texture=slots[0].m_Texture.read();actual=np.asarray(texture.image.convert('RGBA'))
        with Image.open(path) as image:expected=np.asarray(image.convert('RGBA'))
        if actual.shape!=expected.shape or not np.array_equal(actual,expected):
            raise ValueError('头模材质 %d 的贴图像素发生变化；禁止局部渐变或有损重压缩'%i)
        rows.append(dict(slot=i,width=int(actual.shape[1]),height=int(actual.shape[0]),
                         max_channel_error=0,rgba_sha256=hashlib.sha256(actual.tobytes()).hexdigest()))
    return rows
