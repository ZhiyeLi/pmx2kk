"""Resolve full-influence MMD limb followers without relying on bone suffixes."""
import math


def mmd_grant(mmd):
    if mmd is None:
        return {}
    return dict(bone=getattr(mmd, 'additional_transform_bone', ''),
                rotation=bool(getattr(mmd, 'has_additional_rotation', False)),
                location=bool(getattr(mmd, 'has_additional_location', False)),
                influence=float(getattr(mmd, 'additional_transform_influence', 0.)))


LIMBS = {'cf_j_' + joint + '_' + side for side in ('L', 'R')
         for joint in ('shoulder', 'arm00', 'forearm01', 'hand', 'thigh00', 'leg01', 'foot', 'toes')}


def limb_deform_sources(bones, mapping, overrides=None):
    """Follower -> anatomical driver, after geometry and ancestry checks.

    A grant copies a *local* rotation. It is equivalent to a native joint only
    when its parent resolves to the driver's parent and its pivot is nearby.
    Fractional grants, distant accessories, cycles and manual assignments are
    deliberately not collapsed. Landmarks remain on the original control rig.
    """
    by_name = {b['name']: b for b in bones}
    overrides = overrides or {}
    resolved = dict(mapping)
    followers = {}

    def cyclic_grant(name):
        seen = set()
        while name in by_name:
            if name in seen:
                return True
            seen.add(name)
            grant = by_name[name].get('mmd_grant') or {}
            if not (grant.get('rotation') or grant.get('location')) or grant.get('influence', 0.) == 0.:
                break
            name = grant.get('bone')
        return False

    def parent_target(name):
        seen = {name}
        parent = by_name[name].get('parent')
        while parent in by_name and parent not in seen:
            if parent in resolved:
                return resolved[parent]
            seen.add(parent)
            parent = by_name[parent].get('parent')
        return None

    def distance(a, b):
        if len(a) != 3 or len(b) != 3 or not all(math.isfinite(float(x)) for x in (*a, *b)):
            return float('inf')
        return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)))

    # Parents and grant drivers may occur after their followers in a PMX.
    pending = {b['name']: b for b in bones if b['name'] not in mapping and b['name'] not in overrides and not b.get('binding_anchor')}
    while pending:
        progress = False
        for name, b in list(pending.items()):
            grant = b.get('mmd_grant') or {}
            driver = grant.get('bone')
            target = resolved.get(driver)
            influence = float(grant.get('influence', 0.))
            if not grant.get('rotation') or not math.isfinite(influence) or abs(influence - 1.) > 1e-5:
                continue
            if driver == name or driver not in by_name or target not in LIMBS:
                continue
            if cyclic_grant(name):
                continue
            # Do not create a dependency cycle, even in a manually mapped rig.
            owner = driver
            seen = {name}
            while owner in followers and owner not in seen:
                seen.add(owner)
                owner = followers[owner]
            if owner in seen:
                continue
            control = by_name[owner]
            length = distance(control.get('head', []), control.get('tail', []))
            offset = distance(b.get('head', []), control.get('head', []))
            if not math.isfinite(length) or length <= 1e-8 or offset > length * .12:
                continue
            parent = parent_target(driver)
            if parent is None or parent_target(name) != parent:
                continue
            followers[name] = owner
            resolved[name] = target
            del pending[name]
            progress = True
        if not progress:
            break
    return followers
