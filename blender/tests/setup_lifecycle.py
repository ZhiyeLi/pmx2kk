"""Actual installed-addon cleanup test. Use a disposable Blender user profile.

Arguments after --: ZIP, original KK, output directory, interrupt|complete.
interrupt intentionally waits for its driver to kill this owned Blender after
writing crash-ready.json; never run it in the user's interactive Blender.
"""
import json,sys,time
from pathlib import Path
import bpy
args=sys.argv[sys.argv.index('--')+1:]
package,game,output,mode=Path(args[0]),args[1],Path(args[2]),args[3]
output.mkdir(parents=True,exist_ok=True)
bpy.ops.preferences.addon_install(filepath=str(package),overwrite=True)
bpy.ops.preferences.addon_enable(module='pmx2kk_export')
import pmx2kk_export as addon
from pmx2kk_export.setup.owned_player import kernel_api,creation_time
folder=Path(bpy.utils.user_resource('CONFIG',path='pmx2kk-environment'))

def is_alive(record):
    k=kernel_api();h=k.OpenProcess(0x101000,False,record['pid'])
    if not h:return False
    try:return creation_time(h)==record['created'] and k.WaitForSingleObject(h,0)==0x102
    finally:k.CloseHandle(h)

def start_and_wait_for(executable):
    global folder
    assert bpy.ops.pmx2kk_scene.setup_environment(directory=game)=={'FINISHED'}
    folder=addon.setup_ui.TASK[1]
    end=time.monotonic()+400
    while addon.setup_ui.TASK:
        addon.setup_ui.poll()
        if (folder/'owned-player.json').exists():
            record=json.loads((folder/'owned-player.json').read_text(encoding='utf8'))
            if Path(record['executable']).name==executable:
                assert is_alive(record)
                return record,addon.setup_ui.TASK[0]
        if time.monotonic()>end:raise TimeoutError(executable)
        time.sleep(.2)
    raise AssertionError(addon.setup_ui.LAST)

if mode=='interrupt':
    record,worker=start_and_wait_for('Koikatu.exe')
    assert bpy.ops.pmx2kk_scene.cancel_setup()=={'FINISHED'}
    assert not is_alive(record) and worker.poll() is not None
    assert not (folder/'owned-player.json').exists()
    assert json.loads((folder/'status.json').read_text(encoding='utf8'))['phase']=='cancelled'
    maker_cancel=record['pid']
    record,worker=start_and_wait_for('CharaStudio.exe')
    bpy.ops.preferences.addon_disable(module='pmx2kk_export')
    assert not is_alive(record) and worker.poll() is not None
    assert addon.setup_ui.TASK is None and addon.setup_ui.GATE is None
    studio_disable=record['pid']
    bpy.ops.preferences.addon_enable(module='pmx2kk_export')
    record,worker=start_and_wait_for('CharaStudio.exe')
    (output/'crash-ready.json').write_text(json.dumps(dict(record=record,worker=dict(pid=worker.pid,created=creation_time(int(worker._handle))),maker_cancel=maker_cancel,studio_disable=studio_disable)),encoding='utf8')
    while True:time.sleep(1)  # The external driver tests abrupt owner death.
elif mode=='complete':
    assert bpy.ops.pmx2kk_scene.setup_environment(directory=game)=={'FINISHED'}
    folder=addon.setup_ui.TASK[1]
    end=time.monotonic()+1500
    while addon.setup_ui.TASK:
        addon.setup_ui.poll()
        if time.monotonic()>end:raise TimeoutError('setup')
        time.sleep(.2)
    assert addon.setup_ui.LAST['phase']=='complete',addon.setup_ui.LAST
    assert not (folder/'owned-player.json').exists()
    events=[json.loads(s) for s in (folder/'process-events.jsonl').read_text(encoding='utf8').splitlines()]
    for event in events:
        if event['event']=='started':assert not is_alive(event),event
    assert addon.setup_ui.GATE is None
    (output/'repeat-result.json').write_text(json.dumps(dict(phase='complete',all_recorded_players_exited=True,verification=json.loads((folder/'verification.json').read_text()))),encoding='utf8')
    bpy.ops.preferences.addon_disable(module='pmx2kk_export')
    print('SETUP_REPEAT_CLEAN_EXIT_PASSED',flush=True)
else:raise ValueError(mode)
