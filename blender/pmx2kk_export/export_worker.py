"""Fresh Blender process: scene snapshot -> frozen converter -> paired delivery."""
import hashlib
import os
import shutil
import sys
import time
import traceback
import uuid
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE/'engine'))
from common import read_json,write_json,sha256,dependency_errors,VERSION


def publish_pair(files, target):
    """Exclusive links prevent accidental overwrite; rollback an incomplete pair."""
    destinations=[target.with_suffix('.zipmod'),target.with_suffix('.png')]
    for path in destinations:
        if path.exists():raise ValueError('输出已存在，请换一个名称：'+str(path))
    created=[]
    try:
        for src,dst in zip(files,destinations):
            try:os.link(src,dst)
            except OSError as exc:
                if os.name!='nt' or getattr(exc,'winerror',None) not in (1,50):raise
                # FAT/exFAT has no hard links. Stage a complete file, then use
                # Windows' non-overwriting rename rather than a partial copy.
                pending=dst.with_name('.'+dst.name+'.'+uuid.uuid4().hex+'.pending')
                try:
                    with open(pending,'xb') as out,open(src,'rb') as incoming:shutil.copyfileobj(incoming,out,1024*1024)
                    os.rename(pending,dst)
                finally:
                    if pending.exists():pending.unlink()
            created.append(dst)
    except Exception:
        for path in created:path.unlink()
        raise
    return destinations


def run(request_path):
    import bpy
    request_path=Path(request_path);task=request_path.parent;request=read_json(request_path)
    def status(phase,message,**extra):write_json(task/'task-status.json',dict(phase=phase,message=message,**extra))
    def audit(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)) and str(args[0]).lower().endswith('.pmx'):
            raise RuntimeError('场景导出禁止重新读取 PMX；检测到旧数据入口')
    sys.addaudithook(audit)
    try:
        if bpy.app.version[:2]!=(4,5):raise ValueError('此版本支持 Blender 4.5 LTS；请使用经过验证的版本')
        errors=dependency_errors(request['config'])
        if errors:raise ValueError('；'.join(errors))
        for relative,digest in request['input_hashes'].items():
            if sha256(task/'input'/relative)!=digest:raise ValueError('导出快照已损坏：'+relative)
        h=hashlib.sha256()
        for relative,digest in sorted(request['input_hashes'].items()):h.update((relative+digest).encode())
        h.update(str(request['config']).encode());h.update(VERSION.encode());digest=h.hexdigest();key='s'+digest[:12]+'b041'
        cfg=request['config'];job=task/'work'/key;job.mkdir(parents=True)
        data=read_json(task/'input/scene.json')
        r=dict(schema=1,version='0.3.15',source_kind='BLENDER_SCENE',source=str(job/'source.json'),output=str(job.parent),
               game=cfg['game'],sb3=cfg['sb3'],mmd='',shader_template=cfg['shader_template'],base_card=cfg['base_card'],
               name=data['name'],identity=dict(key=key,guid='local.pmx2kk.blender.'+key,source_sha256='',
               ids={n:100000+int(digest[i:i+6],16) for n,i in [('hair',0),('outfit',6),('face',12),('iris_l',18),('iris_r',24)]}),
               materials={},bone_overrides=data['bone_overrides'],confirmed=True,
               settings=dict(height_mode=data['height_mode'],face_skin_match=data['face_skin_match'],proportion_mode='AUTO',fit_environment=cfg['fit_environment'],
               face_mode='SOURCE',eye_refine=True,import_scale=1.,body_width=1.,face_strength=1.,hair_scale=1.,hair_offset=[0,0,0],hood_cut=1.,
               hair_physics=data['hair_physics'],damping=.55,stiffness=.85,elasticity=.35,inertia=.8,outline=0.,simplify_large_meshes=False))
        status('preparing','正在读取当前场景、贴图和形态键',job=str(job),progress=.05)
        from auto_fit import environment
        environment(r)
        from card import read_card,unpack
        if unpack(read_card(r['base_card'])['blocks']['Parameter']).get('sex')!=1:raise ValueError('基础卡必须是原版 KK 女性卡')
        from scene_prepare import prepare
        report,automation=prepare(task/'input',job,r)
        from core import validate_recipe
        validate_recipe(r,building=True)
        status('converting','正在拟合并生成 KK 资源',job=str(job),progress=.15)
        # Reuse only target-game templates; no source-model cache crosses exports.
        template_cache=Path(request['template_cache'])
        template_cache.mkdir(parents=True,exist_ok=True)
        import convert
        original_prepare=convert.prepare
        def prepare_target(recipe,job_path):
            original=recipe['output']
            try:
                recipe['output']=str(template_cache)
                return original_prepare(recipe,job_path)
            finally:recipe['output']=original
        convert.prepare=prepare_target
        convert.convert(r,job,'build')
        outputs=[job/'output'/(key+'-native'+ext) for ext in ('.zipmod','.png')]
        if not all(p.is_file() and p.stat().st_size>8 for p in outputs):raise ValueError('没有生成完整的人物卡与 zipmod')
        target=Path(request['target'])
        runtime=job/'output/PMX2KK.SourceHeadBridge.dll'
        runtime_dir=target.parent/'PMX2KK-Runtime'/sha256(runtime)[:12]
        runtime_dir.mkdir(parents=True,exist_ok=True)
        # Runtime binaries are versioned and do not overwrite another release.
        runtime_target=runtime_dir/'PMX2KK.SourceHeadBridge.dll'
        if not runtime_target.exists():shutil.copy2(runtime,runtime_target)
        (runtime_dir/'安装说明.txt').write_text('将本目录的 PMX2KK.SourceHeadBridge.dll 复制到 KK/BepInEx/plugins。游戏中只保留一份该插件。\n本目录仅供手动安装；导出器不会修改游戏目录。\n',encoding='utf-8-sig')
        status('publishing','正在写入人物卡与 zipmod',job=str(job),progress=.98)
        destinations=publish_pair(outputs,target)
        delivery=dict(addon_version=VERSION,engine_version='0.3.15',source='current Blender scene',pmx_reads=0,
                      snapshot_sha256=digest,outputs=[dict(path=str(p),sha256=sha256(p)) for p in destinations],
                      runtime_plugin=str(runtime_target),job=str(job),warnings=automation['warnings'],game_verified=False)
        write_json(task/'delivery.json',delivery)
        status('complete','已导出人物卡与 zipmod',job=str(job),progress=1,outputs=[str(p) for p in destinations],runtime_plugin=str(runtime_target),warnings=automation['warnings'])
    except Exception as exc:
        status('error',str(exc),traceback=traceback.format_exc())
        raise


if __name__=='__main__':
    run(sys.argv[sys.argv.index('--')+1])

