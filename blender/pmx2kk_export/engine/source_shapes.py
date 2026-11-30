"""Explicit Unity-space shape deltas, independent of FBX morph heuristics."""
import struct
import numpy as np


def write(path, vertices, deltas, uv, part_counts):
    vertices = np.asarray(vertices, dtype='<f4')
    deltas = np.asarray(deltas, dtype='<f4')
    uv = np.asarray(uv, dtype='<f4')
    if (vertices.shape != (sum(part_counts), 3) or uv.shape != (len(vertices), 2)
            or deltas.ndim != 3 or deltas.shape[1:] != vertices.shape):
        raise ValueError('Invalid source expression layout')
    if not all(np.isfinite(x).all() for x in (vertices, deltas, uv)):
        raise ValueError('Non-finite source expression geometry')
    # Source-head vertices are emitted in first triangle-use order per material.
    # The backend verifies this exact layout before applying any shape data.
    with open(path, 'wb') as f:
        f.write(struct.pack('<5i', 0x4b4b5348, 1, len(vertices), len(part_counts), len(deltas)))
        f.write(np.asarray(part_counts, dtype='<i4').tobytes())
        f.write(np.concatenate([vertices, uv], axis=1).astype('<f4').tobytes())
        for delta in deltas:
            ids = np.flatnonzero(np.any(delta != 0, axis=1)).astype('<u4')
            f.write(struct.pack('<i', len(ids)))
            rows = np.empty(len(ids), dtype=[('index', '<u4'), ('delta', '<f4', (3,))])
            rows['index'] = ids
            rows['delta'] = delta[ids]
            f.write(rows.tobytes())
