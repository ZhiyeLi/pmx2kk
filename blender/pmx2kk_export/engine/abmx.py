"""Explicit, validated ABMX profiles; no dependency on Blender or game assemblies.

Positions are Unity parent-local units, scales are multipliers. Card version 2
stores BoneModifier arrays; one coordinate entry applies to every outfit.
"""
import math
from pathlib import Path
if __package__:
    from .core import read_json, fingerprint
else:
    from core import read_json, fingerprint

EXT_ID = 'KKABMPlugin.ABMData'


def vector(value, name, positive=False):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(name + ' must have three components')
    result = [float(v) for v in value]
    if not all(math.isfinite(v) and (not positive or v > 0) for v in result):
        raise ValueError(name + ' contains invalid values')
    return result


def validate_profile(profile):
    if profile.get('schema') != 1 or profile.get('space') != 'unity-parent-local':
        raise ValueError('ABMX profile requires schema 1 and unity-parent-local space')
    modifiers = []
    seen = set()
    for item in profile.get('modifiers', []):
        name = item['bone']
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError('Empty or duplicate ABMX bone: ' + str(name))
        seen.add(name)
        scale = vector(item.get('scale', [1, 1, 1]), 'scale', True)
        position = vector(item.get('position', [0, 0, 0]), 'position')
        rotation = vector(item.get('rotation', [0, 0, 0]), 'rotation')
        length = float(item.get('length', 1))
        if not math.isfinite(length) or length <= 0:
            raise ValueError('ABMX length must be positive and finite')
        modifiers.append([name, [[scale, length, position, rotation]]])
    if not modifiers:
        raise ValueError('ABMX profile has no modifiers')
    return modifiers


def load_profile(recipe):
    path = recipe.get('settings', {}).get('abmx_profile', '')
    if not path:
        return None
    path = Path(path)
    if not path.is_absolute():
        raise ValueError('ABMX profile path must be absolute')
    profile = read_json(path)
    if profile.get('source_sha256') != recipe['identity']['source_sha256']:
        raise ValueError('ABMX profile belongs to a different source PMX')
    for key, value in profile.get('geometry_settings', {}).items():
        if recipe['settings'].get(key) != value:
            raise ValueError('ABMX geometry settings changed: ' + key)
    if 'bone_overrides' in profile and profile['bone_overrides']!=recipe.get('bone_overrides',{}):
        raise ValueError('ABMX bone mapping changed; rebuild the current PMX')
    modifiers = validate_profile(profile)
    validate_shell_profile(profile)
    plugins = Path(recipe['game']) / 'BepInEx/plugins'
    if not any(plugins.rglob('KKABMX.dll')) and not any(plugins.rglob('KKSABMX.dll')):
        raise ValueError('This card requires KKABMX; no installed KKABMX.dll found')
    return dict(profile=profile, modifiers=modifiers, path=str(path), sha256=fingerprint(path))


def apply_to_card(extension, loaded, pack):
    """Preserve unrelated extension data; replace only this explicit ABMX payload."""
    if loaded is not None:
        extension[EXT_ID] = [2, {'boneData': pack(loaded['modifiers'])}]
    return extension


def validate_shell_profile(profile):
    if not profile.get('preserve_source_shell'):
        return
    path = Path(profile.get('target_rig_snapshot', ''))
    if not path.is_absolute() or not path.is_file():
        raise ValueError('Shell compensation requires an absolute target_rig_snapshot path')
    if fingerprint(path) != profile.get('target_rig_sha256'):
        raise ValueError('Shell target snapshot changed; rerun fit_proportions.py')
    snapshot = read_json(path)
    if snapshot.get('predicted') is not True or snapshot.get('source_sha256') != profile['source_sha256']:
        raise ValueError('Shell target snapshot does not match the source PMX')
    if snapshot.get('modifiers') != profile['modifiers']:
        raise ValueError('ABMX modifiers changed after shell prediction; rerun fit_proportions.py')
    if not profile.get('bind_matrices'):
        raise ValueError('Shell compensation requires native template bind matrices')
