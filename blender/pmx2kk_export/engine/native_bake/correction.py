"""Measure native/rest scale differences independently for every export."""
import json
from pathlib import Path
import numpy as np
from card import read_card, write_card, unpack, pack


def correct(card_path, reference, baseline, output):
    ref = json.loads((Path(reference) / 'scene.json').read_text())
    native = json.loads((Path(baseline) / 'scene.json').read_text())
    by_path = {n['path']: n for n in native['nodes']}
    card = read_card(card_path)
    extension = unpack(card['blocks']['KKEx'])
    modifiers = unpack(extension['KKABMPlugin.ABMData'][1]['boneData'])
    rows = {r[0]: r for r in modifiers}
    changes = []
    for n in ref['nodes']:
        target = by_path.get(n['path'])
        if target is None or not n['name'].startswith(('cf_s_', 'cf_j_', 'cf_d_')):
            continue
        scale = np.asarray(target['scale'])
        if np.any(np.abs(scale) < 1e-8):
            raise ValueError('Zero native bone scale: ' + n['name'])
        ratio = np.asarray(n['scale']) / scale
        if not np.isfinite(ratio).all() or np.any(ratio <= 0):
            raise ValueError('Invalid measured bone scale: ' + n['name'])
        if np.max(np.abs(ratio - 1)) < 1e-5:
            continue
        row = rows.setdefault(n['name'], [n['name'], [[[1., 1., 1.], 1., [0., 0., 0.], [0., 0., 0.]]]])
        for coordinate in row[1]:
            coordinate[0] = (np.asarray(coordinate[0]) * ratio).tolist()
        changes.append(dict(bone=n['name'], ratio=ratio.tolist()))
    extension['KKABMPlugin.ABMData'][1]['boneData'] = pack(list(rows.values()))
    card['blocks']['KKEx'] = pack(extension)
    write_card(card, output)
    return changes
