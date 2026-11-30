"""Validate a shared target correction against independent PMX runtime samples."""
import numpy as np
if __package__:from .proportions import Skeleton
else:from proportions import Skeleton

def validate_corrections(calibration,samples,tolerance=2e-4):
 if len({s['source_sha256'] for s in samples})<3:raise ValueError('At least three independent source hashes are required')
 raw=Skeleton(calibration['bones']);keys=list(calibration.get('runtime_scale_corrections',{}));observed={k:[] for k in keys}
 for sample in samples:
  pose=raw.pose({m['bone']:m for m in sample['modifiers']});actual={b['name']:b for b in sample['actual']['bones']}
  for name in keys:
   parent=raw.rows[name]['parent'];local=np.linalg.solve(pose[parent],pose[name]) if parent in pose else pose[name];expected=np.linalg.norm(local[:3,:3],axis=0)
   ratio=np.array(actual[name]['localScale'])/expected;observed[name].append(ratio)
 rows={}
 for name,values in observed.items():
  values=np.array(values);median=np.median(values,axis=0);spread=np.ptp(values,axis=0);current=np.array(calibration['runtime_scale_corrections'][name]);error=float(abs(values-current).max())
  rows[name]=dict(measured_median=median.tolist(),sample_spread=spread.tolist(),maximum_error_from_current=error,passed=bool(error<tolerance and spread.max()<tolerance))
 return dict(schema=1,method='actual local bone scales divided by uncorrected target prediction; independent sources, no per-character coefficients',sample_count=len(samples),distinct_sources=len({s['source_sha256'] for s in samples}),sources=[s['source_sha256'] for s in samples],corrections=rows,passed=all(x['passed'] for x in rows.values()),tolerance=tolerance)
