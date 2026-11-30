"""Check every saved Unity channel against the independent Blender export data.

python source_shapes_roundtrip.py JOB (requires SB3 from JOB/recipe.json).
Reads the finished bundle, not the writer's in-memory result or its audit log.
"""
import json
import struct
import subprocess
import sys
from pathlib import Path
import numpy as np


def read_payload(path):
    with open(path, 'rb') as f:
        magic, version, vertices, parts, channels = struct.unpack('<5i', f.read(20))
        assert (magic, version) == (0x4b4b5348, 1)
        counts = np.frombuffer(f.read(parts*4), '<i4')
        assert counts.sum() == vertices
        points = np.frombuffer(f.read(vertices*20), '<f4').reshape(-1, 5)[:, :3]
        delta = np.zeros((channels, vertices, 3))
        for i in range(channels):
            count, = struct.unpack('<i', f.read(4))
            rows = np.frombuffer(f.read(count*16), dtype=[('index', '<u4'), ('delta', '<f4', (3,))])
            delta[i, rows['index']] = rows['delta']
        assert not f.read()
    return points, delta


def verify(job):
    dest = job/'source-shapes-bundle-dump.json'
    subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(Path(__file__).with_name('dump_source_shapes.ps1')),
                    '-Job', str(job), '-Out', str(dest)], check=True, stdout=subprocess.DEVNULL)
    data = json.loads(dest.read_text(encoding='utf-8-sig'))
    expected, deltas = read_payload(job/'source-head-shapes.bin')
    actual = np.array(data['positions']).reshape(-1, 3)
    shape = data['shapes']; result = np.zeros_like(deltas)
    names = json.loads((job/'source-head-build.json').read_text(encoding='utf-8-sig'))['shapes']
    assert len(shape['channels']) == len(names) == len(deltas)
    for i, channel in enumerate(shape['channels']):
        assert channel['name'] == names[i] and channel['frameCount'] == 1
        frame = shape['shapes'][channel['frameIndex']]
        assert shape['fullWeights'][channel['frameIndex']] == 100
        for v in shape['vertices'][frame['firstVertex']:frame['firstVertex']+frame['vertexCount']]:
            result[i, v['index']] = [v['vertex'][k] for k in ('X', 'Y', 'Z')]
    error = np.max(np.linalg.norm(result-deltas, axis=2), axis=1)
    neutral = float(np.max(np.linalg.norm(actual-expected, axis=1)))
    assert error.max() < 1e-7 and neutral < 1e-5, (error.max(), neutral)
    report = dict(channels=len(names), vertices=len(expected), max_delta_error=float(error.max()), max_neutral_error=neutral,
                  channel_errors=dict(zip(names, error.tolist())))
    (job/'source-shapes-roundtrip.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    return {k:v for k,v in report.items() if k != 'channel_errors'}


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]).resolve()), indent=2))
