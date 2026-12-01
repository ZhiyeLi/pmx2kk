"""Verify the public ZIP in a disposable Blender user profile."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
package = ROOT/'output/PMX2KK-Blender-0.4.10.zip'
manifest = json.loads((ROOT/'output/source-manifest.json').read_text(encoding='utf8'))
with zipfile.ZipFile(package) as archive:
    assert archive.testzip() is None
    assert not any('local-settings.json' in n for n in archive.namelist())
    for name, sha in manifest.items():
        assert hashlib.sha256(archive.read(name)).hexdigest() == sha, name
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md', 'licenses/Apache-2.0.txt'):
        assert archive.read('pmx2kk_export/'+name)
bpy.ops.wm.read_factory_settings(use_empty=True)
sys.path = [p for p in sys.path if p and Path(p).resolve() != ROOT]
bpy.ops.preferences.addon_install(filepath=str(package), overwrite=True)
bpy.ops.preferences.addon_enable(module='pmx2kk_export')
import pmx2kk_export as addon
assert tuple(addon.bl_info['version']) == (0,4,10)
installed = Path(addon.__file__).parent
assert installed.resolve() != (ROOT/'pmx2kk_export').resolve(), 'Test loaded source instead of installed ZIP'
for name, sha in manifest.items():
    assert hashlib.sha256(installed.joinpath(*Path(name).parts[1:]).read_bytes()).hexdigest() == sha, name
assert not (installed/'local-settings.json').exists()
from pmx2kk_export.common import dependency_errors
assert dependency_errors(addon.configuration(bpy.context)), 'Public package unexpectedly supplied a local game environment'
addon.setup_ui.TASK=object()
try:
    try:addon.begin_export(bpy.context,ROOT/'reports/must-not-export.zipmod')
    except ValueError as exc:assert '环境准备' in str(exc)
    else:raise AssertionError('Export raced environment generation')
finally:addon.setup_ui.TASK=None
bpy.ops.preferences.addon_disable(module='pmx2kk_export')
(ROOT/'reports').mkdir(exist_ok=True)
(ROOT/'reports/public-package.json').write_text(json.dumps(dict(package_sha256=hashlib.sha256(package.read_bytes()).hexdigest(), source_files_verified=len(manifest), fresh_install=True, enabled=True, disabled=True, private_config_absent=True), indent=2)+'\n', encoding='utf8')
print('PUBLIC_PACKAGE_VERIFIED')
