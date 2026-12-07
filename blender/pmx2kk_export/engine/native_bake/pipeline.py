"""Per-export native bake. No author snapshots and no player runtime delivery."""
import json
import os
import shutil
import subprocess
import sys
import time
import tempfile
from pathlib import Path

from common import write_json, sha256, launch_owned_process, stop_process, release_process_job

HERE = Path(__file__).resolve().parent
SETUP = HERE.parents[1] / 'setup'


def command(args, log_path, timeout=600):
    with Path(log_path).open('w', encoding='utf8') as log:
        result = subprocess.run([str(a) for a in args], stdout=log, stderr=subprocess.STDOUT,
                                timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        tail = Path(log_path).read_text(encoding='utf8', errors='replace')[-3500:]
        raise RuntimeError('原生资源烘焙失败，日志：' + str(log_path) + '\n' + tail)


def powershell(script, log_path, *args):
    executable = Path(os.environ['WINDIR']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    command([executable, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script, *args], log_path)


def capture(workspace, label, card, mod, runtime=None, verify=False, regression=False, editing=False, extra_mods=(), body_mode='', switch_body_guid='', eye_regression=False):
    from owned_player import record_player, recover_player, single_instance_error, event
    workspace = Path(workspace)
    game = (workspace / 'calibration-game').resolve()
    output = workspace / label
    output.mkdir(exist_ok=False)
    recover_player(workspace)
    shutil.copy2(card, output / 'Character.png')
    shutil.copy2(mod, game / 'mods/bake-input.zipmod')
    for old in (game/'mods').glob('bake-extra-*.zipmod'):old.unlink()
    for i,extra in enumerate(extra_mods):shutil.copy2(extra,game/('mods/bake-extra-%d.zipmod'%i))
    bridge = game / 'BepInEx/plugins/PMX2KK.SourceHeadBridge.dll'
    if runtime:
        shutil.copy2(runtime, bridge)
    elif bridge.exists():
        bridge.unlink()
    write_json(output / 'request.json', dict(card=str(output / 'Character.png'), reference=bool(runtime), verify=verify, regression=regression, editing=editing,bodyMode=body_mode,switchBodyGUID=switch_body_guid,eyeRegression=eye_regression))
    result = dict(card_sha256=sha256(card), mod_sha256=sha256(mod), reference=bool(runtime))
    env = dict(os.environ, PMX2KK_BAKE_ROOT=str(output))
    for key in ('PMX2KK_SETUP_OUTPUT', 'PMX2KK_AUDIT_ROOT'):
        env.pop(key, None)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    with (output / 'player.log').open('w', encoding='utf8') as log:
        process = launch_owned_process([str(game / 'CharaStudio.exe'), '-screen-width', '640', '-screen-height', '480',
                                       '-screen-fullscreen', '0', '-logFile', str(output / 'unity.log')],
                                      cwd=game, env=env, startupinfo=startup, stdout=log, stderr=subprocess.STDOUT)
        try:
            record_player(workspace, process, game / 'CharaStudio.exe')
            end = time.monotonic() + 300
            while True:
                error = output / 'error.txt'
                if error.exists():
                    raise RuntimeError(error.read_text(encoding='utf8'))
                if (output / 'complete.txt').exists():
                    result['complete'] = True
                    break
                if process.poll() is not None:
                    raise RuntimeError('KK 烘焙进程提前退出，日志：' + str(output / 'unity.log'))
                native_log=output/'unity.log'
                if native_log.is_file():
                    with native_log.open('rb') as incoming:
                        incoming.seek(max(0,native_log.stat().st_size-65536));tail=incoming.read()
                    if b'Crash!!!' in tail or b'**** Crash!' in tail or b'[Position out of bounds!]' in tail:
                        raise RuntimeError('游戏读取资源时发生原生错误，本次后台进程已停止。日志：'+str(native_log))
                if single_instance_error(process.pid):
                    raise RuntimeError('KK 报告 Player is already running。本次后台进程已回收；请关闭占用的 KK/Studio 后重试。')
                if time.monotonic() > end:
                    raise TimeoutError('KK 资源采集超时，日志：' + str(output / 'unity.log'))
                time.sleep(.5)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                event(workspace, 'exit_timeout', pid=process.pid)
        finally:
            stop_process(process)
            release_process_job(process)
            game_log=game/'BepInEx/LogOutput.log'
            if game_log.is_file():shutil.copy2(game_log,output/'bepinex.log')
            result.update(pid=process.pid, exit_confirmed=process.poll() is not None)
            write_json(output / 'result.json', result)
            event(workspace, 'exit_confirmed', pid=process.pid, returncode=process.returncode)
            record = workspace / 'owned-player.json'
            if record.exists():
                record.unlink()
    return output / 'capture'


def bake(recipe, job, config, status):
    sys.path.insert(0, str(SETUP))
    from dependencies import game_dependencies, python_dependencies, implant_template
    from process_guard import SetupGate
    report_workspace = Path(job) / 'native-bake'
    report_workspace.mkdir(exist_ok=False)
    workspace = report_workspace
    status('baking', '正在准备原生资源烘焙环境', job=str(job), progress=.82)
    # Native Python extensions stay loaded until this worker exits. Keep their
    # files in the diagnostic workspace, outside the temporary game cleanup.
    python_dependencies(workspace)
    from game_profile import detect
    gate = SetupGate()
    # Unity 2019 Addressables still uses Windows MAX_PATH in deeply nested jobs.
    # Launch from a short owned copy, while retaining reports in the export job.
    short_root=Path(tempfile.mkdtemp(prefix='pmx2kk-bake-'))
    try:
        # Shorten the whole working path, not just the Unity executable. The
        # unpacked CSV/texture paths can otherwise exceed MAX_PATH as well.
        workspace=short_root/'bake'
        powershell(SETUP/'player_alias.ps1',report_workspace/'create-alias.log',
                   '-Game',report_workspace,'-Alias',workspace)
        # Extraction has the same legacy Windows path limit as Unity/SB3.
        # The user's export directory may be deeply nested or use long names.
        dependencies = game_dependencies(short_root,detect(config['game'])['kind'])
        gate.acquire(lambda message: status('waiting', message, job=str(job), progress=.82))
        extra=['-ShortWorkspace',short_root] if short_root else []
        powershell(HERE / 'prepare_game.ps1', workspace / 'prepare-game.log',
                   '-Game', config['game'], '-Workspace', workspace, '-Dependencies', dependencies,*extra)
        game = (workspace / 'calibration-game').resolve()
        powershell(HERE / 'build_capture.ps1', workspace / 'compile-capture.log', '-Game', game,
                   '-Output', game / 'BepInEx/plugins/PMX2KK.AssetCapture.dll')
        key = recipe['identity']['key']
        original_card = Path(job) / 'output' / (key + '-native.png')
        original_mod = original_card.with_suffix('.zipmod')
        runtime = Path(job) / 'output/PMX2KK.SourceHeadBridge.dll'
        status('baking', '正在采集当前模型的拟合结果（1/4）', job=str(job), progress=.85)
        reference = capture(workspace, 'reference', original_card, original_mod, runtime)
        status('baking', '正在测量原生骨架补偿（2/4）', job=str(job), progress=.88)
        baseline = capture(workspace, 'baseline', original_card, original_mod)
        from .correction import correct
        corrected = workspace / 'corrected.png'
        corrections = correct(original_card, reference, baseline, corrected)
        write_json(workspace / 'scale-corrections.json', corrections)
        status('baking', '正在校验补偿骨架与身体碰撞体（3/4）', job=str(job), progress=.90)
        standard = capture(workspace, 'standard', corrected, original_mod)
        from .assets import prepare
        from .face import write as write_face
        from .colliders import fit
        from .package import package
        status('baking', '正在保留原始头颈并烘焙表情与碰撞配置', job=str(job), progress=.93)
        prepare(workspace, original_mod, reference, standard,Path(job)/'source-head-build.json',game)
        if detect(config['game'])['kind']=='KKS':
            from .modern_assets import write as write_modern_assets
            write_modern_assets(workspace,game,implant_template())
        else:
            powershell(HERE / 'build_assets.ps1', workspace / 'build-assets.log', '-Workspace', workspace,
                       '-Game', game, '-Sb3', config['sb3'], '-ImplantTemplate', implant_template())
        from .body_attributes import restore_bundle
        restore_bundle(workspace)
        write_face(workspace, original_mod)
        fit(workspace, standard, reference)
        from .transparency import write as write_transparency
        write_transparency(workspace,job,game)
        from .editing import write as expose_editing
        expose_editing(workspace, game, standard)
        outputs = package(workspace)
        status('baking', '正在无自有 DLL 的环境中校验输出（4/4）', job=str(job), progress=.96)
        verified = capture(workspace, 'verified', outputs[1], outputs[0], verify=True)
        from .validation import validate
        evidence = validate(workspace, reference, standard, verified)
        status('baking','正在恢复原始头颈面并生成独立身体包、皮肤配色与颈部连接',job=str(job),progress=.97)
        from .optional_body import generate
        from .optional_validation import validate as validate_optional
        optional_dir=workspace/'optional-output'
        with_body=bool(recipe['settings'].get('optional_body',True))
        optional=generate(workspace,Path(job),optional_dir,with_body=with_body,game=game)
        source_mod=optional_dir/'Character.zipmod';source_card=optional_dir/'Character.png'
        # Source skin recovery has now removed its final outfit triangles. Add
        # draw-only opaque coverage afterward so it cannot retain removed faces.
        from .opaque_coverage import finalize as finalize_transparency
        optional['transparency_coverage']=finalize_transparency(source_mod)
        source_verified=capture(workspace,'source-only-verified',source_card,source_mod,verify=True,body_mode='source')
        outputs=[source_mod,source_card];body_verified=None
        if with_body:
            body_mod=optional_dir/'Character-KKBody.zipmod';body_card=optional_dir/'Character-KKBody.png'
            body_verified=capture(workspace,'optional-body-verified',body_card,source_mod,verify=True,body_mode='optional',extra_mods=[body_mod],switch_body_guid=optional['source_guid'])
            outputs+=[body_mod,body_card]
        optional['verification']=validate_optional(verified,source_verified,body_verified,optional)
        evidence['optional_body']=optional
        write_json(workspace / 'validation.json', evidence)
        return [report_workspace/p.relative_to(workspace) for p in outputs], evidence
    finally:
        gate.close()
        # No private helper is left active for users opening the diagnostic copy.
        plugins = workspace / 'calibration-game/BepInEx/plugins'
        for name in ('PMX2KK.AssetCapture.dll', 'PMX2KK.SourceHeadBridge.dll'):
            path = plugins / name
            if path.exists():
                path.rename(path.with_suffix('.dll.bake-only'))
        if short_root:
            # Remove the game link before scanning diagnostic JSON, so traversal
            # cannot follow its read-only links into the original game assets.
            alias=workspace/'calibration-game'
            if alias.exists() and alias.resolve()==short_root/'calibration-game':os.rmdir(alias)
            # Keep diagnostic paths usable after the short alias is removed.
            if workspace!=report_workspace and workspace.exists():
                def durable(value):
                    if isinstance(value,str) and value.startswith(str(workspace)):
                        return str(report_workspace)+value[len(str(workspace)):]
                    if isinstance(value,list):return [durable(v) for v in value]
                    if isinstance(value,dict):return {k:durable(v) for k,v in value.items()}
                    return value
                for path in workspace.rglob('*.json'):
                    if 'calibration-game' in path.relative_to(workspace).parts:continue
                    try:
                        old=json.loads(path.read_text(encoding='utf-8-sig'));new=durable(old)
                        if old!=new:write_json(path,new)
                    except (ValueError,UnicodeError):pass
            # Only this mkdtemp directory and its owned alias can be removed.
            # Python 3.11 rmtree removes directory junctions without traversing them.
            if workspace!=report_workspace and workspace.exists() and workspace.resolve()==report_workspace.resolve():os.rmdir(workspace)
            if short_root.parent==Path(tempfile.gettempdir()).resolve() and short_root.name.startswith('pmx2kk-bake-'):
                shutil.rmtree(short_root)
