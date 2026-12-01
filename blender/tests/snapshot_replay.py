"""Install the public ZIP and rerun a copied failed export snapshot.

Arguments: addon.zip copied-request.json. Input/config paths must be prepared
by the test driver; this script never changes the user's original backlog.
"""
import json
import sys
from pathlib import Path
import bpy

package,request=map(lambda p:Path(p).resolve(),sys.argv[sys.argv.index('--')+1:])
bpy.ops.preferences.addon_install(filepath=str(package),overwrite=True)
bpy.ops.preferences.addon_enable(module='pmx2kk_export')
import pmx2kk_export as addon
assert addon.bl_info['version']==(0,4,10)
root=Path(addon.__file__).parent
assert root != Path(__file__).resolve().parents[1]/'pmx2kk_export'
sys.path.insert(0,str(root));sys.path.insert(1,str(root/'engine'))
from export_worker import run
run(request)
status=json.loads((request.parent/'task-status.json').read_text(encoding='utf-8-sig'))
assert status['phase']=='complete',status
print('SNAPSHOT_REPLAY_PASSED',status['job'],flush=True)
