"""Per-export native bake. No author snapshots and no player runtime delivery."""
import json
import os
import shutil
import subprocess
import sys
import time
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


def capture(workspace, label, card, mod, runtime=None, verify=False):
    from owned_player import record_player, recover_player, single_instance_error, event
    workspace = Path(workspace)
    game = workspace / 'calibration-game'
    output = workspace / label
    output.mkdir(exist_ok=False)
    recover_player(workspace)
    shutil.copy2(card, output / 'Character.png')
    shutil.copy2(mod, game / 'mods/bake-input.zipmod')
    bridge = game / 'BepInEx/plugins/PMX2KK.SourceHeadBridge.dll'
    if runtime:
        shutil.copy2(runtime, bridge)
    elif bridge.exists():
        bridge.unlink()
    write_json(output / 'request.json', dict(card=str(output / 'Character.png'), reference=bool(runtime), verify=verify))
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
    workspace = Path(job) / 'native-bake'
    workspace.mkdir(exist_ok=False)
    status('baking', '正在准备原生资源烘焙环境', job=str(job), progress=.82)
    python_dependencies(workspace)
    dependencies = game_dependencies(workspace)
    gate = SetupGate()
    try:
        gate.acquire(lambda message: status('waiting', message, job=str(job), progress=.82))
        powershell(HERE / 'prepare_game.ps1', workspace / 'prepare-game.log',
                   '-Game', config['game'], '-Workspace', workspace, '-Dependencies', dependencies)
        game = workspace / 'calibration-game'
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
        status('baking', '正在烘焙动态接缝、表情和碰撞配置', job=str(job), progress=.93)
        prepare(workspace, original_mod, reference, standard)
        powershell(HERE / 'build_assets.ps1', workspace / 'build-assets.log', '-Workspace', workspace,
                   '-Game', game, '-Sb3', config['sb3'], '-ImplantTemplate', implant_template())
        write_face(workspace, original_mod)
        fit(workspace, standard, reference)
        outputs = package(workspace)
        status('baking', '正在无自有 DLL 的环境中校验输出（4/4）', job=str(job), progress=.96)
        verified = capture(workspace, 'verified', outputs[1], outputs[0], verify=True)
        from .validation import validate
        evidence = validate(workspace, reference, standard, verified)
        write_json(workspace / 'validation.json', evidence)
        return outputs, evidence
    finally:
        gate.close()
        # No private helper is left active for users opening the diagnostic copy.
        plugins = workspace / 'calibration-game/BepInEx/plugins'
        for name in ('PMX2KK.AssetCapture.dll', 'PMX2KK.SourceHeadBridge.dll'):
            path = plugins / name
            if path.exists():
                path.rename(path.with_suffix('.dll.bake-only'))
