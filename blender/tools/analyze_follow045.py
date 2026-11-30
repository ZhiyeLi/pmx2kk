"""Compare recorded solver and displayed rotations, in the same bone frame."""
import csv
import json
import struct
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def angle(a, b):
    return np.degrees(2*np.arccos(np.clip(np.abs(np.sum(a*b, axis=-1)), 0, 1)))


def phase(folder, name):
    with (folder/(name+'.bin')).open('rb') as stream:
        bones, frames = struct.unpack('<ii', stream.read(8))
        data = np.frombuffer(stream.read(), dtype='<f4').reshape(frames, 1+bones*8)
    dt = data[:, 0]
    q = data[:, 1:].reshape(frames, bones, 2, 4).astype(float)
    q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
    q = q[120:]
    dt = dt[120:]
    names = (folder/'bones.txt').read_text(encoding='utf-8-sig').splitlines()
    rows = []
    for i, bone in enumerate(names):
        pair = q[:, i]
        # Span is independent of the initial phase and quaternion sign.
        sampled = pair[::4]
        spans = [float(angle(sampled[:, channel, None], sampled[None, :, channel]).max())
                 for channel in range(2)]
        # High-frequency alternating contact noise: compare each quaternion
        # against the midpoint of its two neighbours (same input/output dt).
        centered = pair.copy()
        centered *= np.where(np.sum(centered*centered[:1], axis=-1, keepdims=True)<0, -1., 1.)
        middle = centered[2:]+centered[:-2]
        middle /= np.maximum(np.linalg.norm(middle, axis=-1, keepdims=True), 1e-12)
        noise = angle(centered[1:-1], middle)
        rows.append(dict(bone=bone, raw_span_deg=spans[0], displayed_span_deg=spans[1],
                         raw_noise_rms_deg=float(np.sqrt(np.mean(noise[:, 0]**2))),
                         displayed_noise_rms_deg=float(np.sqrt(np.mean(noise[:, 1]**2))),
                         displayed_step_p95_deg=float(np.quantile(angle(pair[1:,1], pair[:-1,1]), .95))))
    return dict(frames=len(q), mean_dt=float(dt.mean()), bones=rows)


def analyze(label):
    folder = ROOT/'reports/regression0310'/label
    result = {p.stem: phase(folder, p.stem) for p in folder.glob('*.bin')}
    (folder/'rotation-summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    for name, data in result.items():
        ears = [b for b in data['bones'] if 'ear_' in b['bone'].lower() or '耳' in b['bone']]
        print(label, name, 'samples', data['frames'])
        for b in ears:
            print(b['bone'], 'span raw/display', round(b['raw_span_deg'], 2), round(b['displayed_span_deg'], 2),
                  'noise RMS raw/display', round(b['raw_noise_rms_deg'], 3), round(b['displayed_noise_rms_deg'], 3))
    return result


if __name__ == '__main__':
    for label in sys.argv[1:]:
        analyze(label)
