"""Run in one disposable Blender session: -- old.zip broken.zip fixed.zip."""
import importlib
import json
import sys
import time
from pathlib import Path
import bpy

old, broken, fixed = map(lambda p: str(Path(p).resolve()), sys.argv[sys.argv.index('--')+1:])


def install(path):
    # Extraction in the same coarse mtime tick can skip Blender's root reload.
    time.sleep(1.1)
    bpy.ops.preferences.addon_install(filepath=path, overwrite=True)
    bpy.ops.preferences.addon_enable(module='pmx2kk_export')
    return sys.modules['pmx2kk_export']


previous = install(old)
previous_common = sys.modules['pmx2kk_export.common']
sentinel = bpy.data.objects.new('upgrade preserves user scene', None)
bpy.context.collection.objects.link(sentinel)
sentinel.pmx2kk_character.display_name = 'Keep this setting'
failure = ''
try:
    install(broken)
except RuntimeError as exc:
    failure = str(exc)
assert 'launch_owned_process' in failure, 'Failed to reproduce the reported cached-module error: '+failure
addon = install(fixed)
assert tuple(addon.bl_info['version']) == (0,4,10)
assert sys.modules['pmx2kk_export.common'] is not previous_common
assert addon.launch_owned_process is sys.modules['pmx2kk_export.common'].launch_owned_process
assert addon.setup_ui.launch_owned_process is addon.launch_owned_process
assert all(cls.is_registered for cls in addon.CLASSES)
assert sentinel.pmx2kk_character.display_name == 'Keep this setting'
# Direct script reload must remove its previous registrations before replacing
# modules too. It must not clear other addons or the user's scene.
addon = importlib.reload(addon)
addon.register()
assert all(cls.is_registered for cls in addon.CLASSES)
assert sentinel.pmx2kk_character.display_name == 'Keep this setting'
bpy.ops.preferences.addon_disable(module='pmx2kk_export')
assert not any(cls.is_registered for cls in addon.CLASSES)
bpy.ops.preferences.addon_enable(module='pmx2kk_export')
assert all(cls.is_registered for cls in addon.CLASSES)
report = dict(old_error_reproduced=True, failed_install_recovered_without_restart=True, scene_preserved=True,
              child_modules_refreshed=True, direct_reload=True, reenable=True)
Path(fixed).with_suffix('.upgrade.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
print('PACKAGE_UPGRADE_VERIFIED', report)
