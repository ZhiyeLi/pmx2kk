"""Verify a mismatched payload aborts the build and leaves the bundle untouched.

Use a disposable exported JOB; the original payload is restored in finally.
"""
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

job = Path(sys.argv[1]).resolve()
recipe = json.loads((job/'recipe.json').read_text(encoding='utf-8-sig'))
bundle = job/'package/abdata/chara/pmx2kk'/recipe['identity']['key']/'face.unity3d'
payload = job/'source-head-shapes.bin'
original = payload.read_bytes()
digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
broken = bytearray(original)
parts, = struct.unpack_from('<i', broken, 12)
struct.pack_into('<f', broken, 20+parts*4, 123.0)
try:
    payload.write_bytes(broken)
    process = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                              str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine/backend/source_head.ps1'),
                              '-Recipe', str(job/'recipe.json')], capture_output=True)
    assert process.returncode != 0
    assert b'vertex order/basis mismatch' in process.stdout+process.stderr
    assert hashlib.sha256(bundle.read_bytes()).hexdigest() == digest
finally:
    payload.write_bytes(original)
print('MISMATCH_REJECTED_EXISTING_BUNDLE_UNCHANGED')
