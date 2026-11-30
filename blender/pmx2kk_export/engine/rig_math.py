"""Anatomical frame operations, without Blender."""
import numpy as np

def unit(v):
 v=np.asarray(v,dtype=float);n=np.linalg.norm(v)
 if n<1e-10:raise ValueError('Degenerate anatomical direction')
 return v/n

def palm_frame(points,side):
 wrist=points['cf_j_hand_'+side];long=unit(points['cf_j_middle01_'+side]-wrist);across=points['cf_j_index01_'+side]-points['cf_j_little01_'+side];across=unit(across-long*(long@across));return np.column_stack([long,across,np.cross(long,across)])
