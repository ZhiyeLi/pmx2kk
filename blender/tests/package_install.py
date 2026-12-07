"""Verify the public ZIP in a disposable Blender user profile."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
package = ROOT/'output/PMX2KK-Blender-0.5.5.zip'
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
assert tuple(addon.bl_info['version']) == (0,5,5)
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
# An upgraded 0.4.10 status must never hand out its stale runtime folder.
import os
environment=Path(bpy.utils.user_resource('CONFIG',path='pmx2kk-environment',create=True))
old=environment/'KK-Runtime';old.mkdir(exist_ok=True)
(old/'PMX2KK.SourceHeadBridge.dll').write_bytes(b'old-runtime-marker')
addon.setup_ui.LAST=dict(phase='complete',runtime_folder=str(old))
opened=[];original_startfile=os.startfile
try:
    os.startfile=lambda path:opened.append(Path(path))
    for game,exe in [('KK','Koikatu.exe'),('KKS','KoikatsuSunshine.exe')]:
        fake=environment/('detection-only-'+game);fake.mkdir();(fake/exe).touch()
        addon.preferences(bpy.context).game=str(fake)
        assert bpy.ops.pmx2kk_scene.open_setup_folder(runtime=True)=={'FINISHED'}
finally:os.startfile=original_startfile
assert opened==[environment/'KK-Dependencies-0.5.5',environment/'KKS-Dependencies-0.5.5']
assert any(opened[1].rglob('KKSABMX.dll')) and not any(opened[1].rglob('KKABMX.dll'))
names=[p.name.lower() for p in opened[0].rglob('*.dll')]
assert not any('pmx2kk' in name for name in names)
for dependency in ('modboneimplantor','uncensorselector','overlaymods'):
    assert any(dependency in name for name in names),dependency
assert (old/'PMX2KK.SourceHeadBridge.dll').read_bytes()==b'old-runtime-marker'
bpy.ops.preferences.addon_disable(module='pmx2kk_export')
(ROOT/'reports').mkdir(exist_ok=True)
(ROOT/'reports/public-package.json').write_text(json.dumps(dict(package_sha256=hashlib.sha256(package.read_bytes()).hexdigest(), source_files_verified=len(manifest), fresh_install=True, enabled=True, disabled=True, private_config_absent=True, old_dependency_folder_upgrade=True), indent=2)+'\n', encoding='utf8')
print('PUBLIC_PACKAGE_VERIFIED')
