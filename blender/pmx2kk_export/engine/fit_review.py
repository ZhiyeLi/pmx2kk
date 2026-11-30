"""Post-conversion evidence and explicit manual-review boundaries in the plugin."""
import numpy as np
from core import read_json,write_json,VERSION

def write_review(job):
 profile=read_json(job/'auto-abmx.json');sections=read_json(job/'source-body-sections.json')['sections'];tongue=read_json(job/'source-tongue.json');head=read_json(job/'source-head-build.json');deltas=np.load(job/'source-head-adapted.npz')['deltas'];magnitude=np.linalg.norm(deltas,axis=2).max(1);inactive=[name for name,value in zip(head['shapes'],magnitude) if value<1e-5];counts={k:sum(r['evidence']==k for r in sections) for k in ['skin material','body material proxy','clothed envelope','missing closed section']}
 result=dict(height=profile.get('height_fit',{}),schema=1,source_sha256=profile['source_sha256'],body_evidence=counts,body_parameters=profile['body_parameters'],body_surface=profile['surface_fit'],neck_fit=profile.get('neck_fit',{}),tongue=tongue,inactive_native_channels=inactive,game_verified=False,requires_manual_review=['Covered or missing source anatomy cannot be exactly recovered from clothes','Estimated tongue actions need front/side lip clearance review','Not every source supplies every native expression; inactive channels can be neutral or unsupported','Garment physics, material transparency, extreme poses and source licenses remain manual review items'])
 if (job/'body-seam.json').exists():
  seam=read_json(job/'body-seam.json');physics=read_json(job/'source-physics.json');follow=read_json(job/'body-follow.json')
  result.update(foot_measurements=profile.get('foot_fit',{}),neck_stitching={k:seam[k] for k in ['method','source_boundary_vertices','partial_source_head','maximum_neck_change']},body_follow=follow,physics=dict(enabled=physics['enabled'],chains=sum(not n['parent'] for n in physics['nodes']),nodes=len(physics['nodes']),dynamic_vertices=sum(len(part['vertices']) for part in physics['parts']),unmapped_dynamic_bones=physics.get('unmapped_dynamic_bones',[]),unexported_dynamic_bones=physics.get('dynamic_bones_without_exported_vertices',[]),method=physics['method']))
  result['requires_manual_review']+=['Native DynamicBone approximates PMX rigid-body joints; extreme contacts and accessories without reliable source chains require review','Head and body share a seam target color but different shaders and source painted shading can remain visible under unusual lighting','Open face shells receive a local lower-jaw/neck patch only; missing rear skull anatomy is not reconstructed']
 fit=read_json(job/'fit.json') if (job/'fit.json').exists() else {}
 budget=fit.get('body',{}).get('vertex_budget',{})
 result['mesh_budget']=budget
 if budget.get('simplified'):result['requires_manual_review'].append('Mesh reduction interpolates geometry and weights; inspect fingers and joints in motion, since original per-vertex correspondence no longer exists')
 if (job/'texture-alpha.json').exists():result['texture_alpha']=read_json(job/'texture-alpha.json')
 if (job/'source-mouth.json').exists():
  result['mouth']=read_json(job/'source-mouth.json');result['requires_manual_review'].append('Estimated mouth endpoints require lip/teeth clearance review; missing source oral geometry is not reconstructed')
 if (job/'source-head-occlusion.json').exists():
  result['closed_eye_occlusion']=read_json(job/'source-head-occlusion.json')
 if (job/'body-seam.json').exists():result['neck_stitching']['boundary_parameterization']=read_json(job/'body-seam.json').get('boundary_parameterization','legacy azimuth')
 write_json(job/'fit-review.json',result)
 lines=[VERSION+' 转换后检查（游戏验收尚未执行）','',f"身体截面：明确皮肤 {counts['skin material']}；身体材质代理 {counts['body material proxy']}；衣物上界 {counts['clothed envelope']}；缺失 {counts['missing closed section']}。",'身体参数根据本次 PMX 重新解算。衣物上界和缺失数据不能证明裸体体型已精确恢复。','舌头处理：'+tongue['method'],'未补出的舌头通道：'+', '.join(tongue.get('unsupported',[])),'估算的舌头通道：'+', '.join(r['channel'] for r in tongue.get('synthesized',[])),'','需检查：眼睑与视线组合、各口型与舌尖、手臂/腰部、去衣后的体型、行走和保存重载。','没有有效位移的接口（包含合法的中性/闭嘴接口）：']+inactive
 if 'physics' in result:lines+=['',VERSION+' 自动接合与物理：',f"接缝源边界 {result['neck_stitching']['source_boundary_vertices']} 点；当前源模型动态链 {result['physics']['chains']} 条。",'仅躯干部位追加 KK 胸/臀物理，手指、肢体和颈部保留源映射权重；头发及配饰链由当前 PMX 骨架/刚体提取，再使用 KK DynamicBone。','色相选取两侧偏暖中间色，头身纹理向接缝渐变；运行库加载时自动计算。','仍需检查：极端姿态穿插、复杂衣裙自碰撞、没有有效源物理链的配饰、不同光照下头身材质差异。']
 if budget.get('simplified'):lines+=['','已自动减面：'+str(budget)+ '。减面会插值几何与权重，须复核手指、腋下与关节运动，不能宣称逐顶点还原。']
 lines+=['身高策略：'+str(profile.get('height_fit',{})),'肤色实验：'+str(read_json(job/'recipe.json')['settings'].get('face_skin_match',False))+'；启用时先以身体采样色做面部皮肤线性光 RGB 增益，按统一曝光余量保留高光，再执行接缝渐变；眼距定位脸颊采样，仍需复核源绘制阴影和不同着色器明暗。']
 lines+=['输出贴图副本为固定裁切着色器保留非零 alpha；零 alpha 空白和源文件不变。透明混合与发光效果仍需人工检查。']
 if 'mouth' in result:
  lines+=['嘴型补全：'+result['mouth']['method'],'估算端点：'+', '.join(x['channel'] for x in result['mouth']['synthesized'] if x['status']=='estimated'),'超出当前模型尺寸限制、保留原回退的端点：'+', '.join(x['channel'] for x in result['mouth']['synthesized'] if x['status']=='rejected'),'优先源具体表情；未提供牙齿/口腔几何时不能补出其细节。估算嘴型须检查嘴唇与牙齿、侧面和舌尖接触。']
 if 'closed_eye_occlusion' in result:lines+=['闭眼遮挡：'+result['closed_eye_occlusion']['method'],'完全闭眼时按当前眼骨与眼睑表面计算隐藏虹膜端点；不改中性眼形和睑缘。眨眼中间状态与斜视组合仍需复核。']
 if 'neck_stitching' in result:lines+=['补面边界参数化：'+result['neck_stitching'].get('boundary_parameterization','')]
 text='\n'.join(lines);(job/'FIT_REVIEW.txt').write_text(text,encoding='utf-8-sig');path=job/'PRECHECK.txt';prior=path.read_text(encoding='utf-8-sig').split('\n\n=== 转换后检查 ===')[0];path.write_text(prior+'\n\n=== 转换后检查 ===\n'+text,encoding='utf-8-sig')
