"""Conservative cleanup of small global-control influences on a deform surface.

Never maps an arbitrary unknown bone, deletes geometry, or changes the source
scene. Call on the isolated export copy before both preflight and skin transfer.
"""
import math
from collections import defaultdict
from core import canonical

MAX_CONTROL_WEIGHT = .03
MIN_DOMINANT_WEIGHT = .8
MIN_SUPPORT_NEIGHBORS = 2
MAX_SUPPORT_RINGS = 2
CONTROL_ALIASES = {canonical(n) for n in (
    '全ての親', 'すべての親', 'センター', 'グルーブ',
    'all parent', 'motherbone', 'master', 'root', 'center', 'groove')}
TORSO_TARGETS = ('cf_j_waist01', 'cf_j_spine01', 'cf_j_head')


def repair(bones, mapping, weights, triangles, overrides=None):
    """Return new rows and an audit; unsupported rows remain untouched.

    Require a named global control which is an ancestor of all torso targets,
    at most 3% unresolved weight, and two originally clean mesh neighbors with
    the same dominant deform target. Decisions never use previously repaired
    neighbors. Explicit mapping overrides, including exclusions, take priority.
    """
    by_name = {b['name']: b for b in bones}
    overrides = overrides or {}

    def lineage(name):
        seen = set()
        while name in by_name and name not in seen:
            seen.add(name)
            yield name
            name = by_name[name]['parent']

    resolved = {name: next((mapping[p] for p in lineage(name) if p in mapping), None) for name in by_name}
    target_ancestors = []
    for target in TORSO_TARGETS:
        paths = [set(lineage(name)) for name in by_name if mapping.get(name) == target]
        target_ancestors.append(set.intersection(*paths) if paths else set())
    global_ancestors = set.intersection(*target_ancestors)
    rooted = {name for name in global_ancestors if by_name[list(lineage(name))[-1]]['parent'] is None}
    controls = {name for name, bone in by_name.items()
                if name not in overrides and resolved[name] is None and name in rooted
                and any(canonical(bone.get(key, '')) in CONTROL_ALIASES for key in ('name', 'original', 'english'))}
    rows = [list(row) for row in weights]
    signatures, candidates, rejected = {}, {}, []
    for i, row in enumerate(rows):
        if not row or any(not math.isfinite(w) or w < 0 for _, w in row):
            continue
        total = sum(w for _, w in row)
        if total <= 1e-8:
            continue
        unknown = [(n, w) for n, w in row if w > 1e-8 and not resolved.get(n)]
        distribution = defaultdict(float)
        for name, weight in row:
            if resolved.get(name):
                distribution[resolved[name]] += weight / total
        if not distribution:
            continue
        dominant, strength = max(distribution.items(), key=lambda x: x[1])
        if not unknown:
            signatures[i] = (dominant, strength)
            continue
        if not any(name in controls for name, _ in unknown):
            continue
        removed = sum(w for _, w in unknown) / total
        reason = ('other_unmapped_bone' if any(n not in controls for n, _ in unknown)
                  else 'control_weight_exceeds_budget' if removed > MAX_CONTROL_WEIGHT + 1e-8
                  else 'ambiguous_deform_target' if strength < MIN_DOMINANT_WEIGHT
                  else None)
        record = dict(vertex=i, removed_fraction=removed, control_weights=unknown, dominant_target=dominant)
        if reason:
            rejected.append(dict(record, reason=reason))
        else:
            candidates[i] = record
    adjacent = defaultdict(set)
    for triangle in (triangles if candidates else ()):
        for vi in triangle:
            vi = int(vi)
            adjacent[vi].update(int(other) for other in triangle if int(other) != vi)
    changes = []
    for i, record in candidates.items():
        # A seam/boundary vertex may have only one clean direct neighbor. Inspect
        # at most two edge rings, staying within the same deform patch. Never
        # traverse a rejected vertex or use a repaired row as clean evidence.
        support, seen, frontier = set(), {i}, {i}
        for _ in range(MAX_SUPPORT_RINGS):
            following = set()
            for current in frontier:
                for n in adjacent[current] - seen:
                    seen.add(n)
                    clean = n in signatures and signatures[n][0] == record['dominant_target'] and signatures[n][1] >= MIN_DOMINANT_WEIGHT
                    candidate = n in candidates and candidates[n]['dominant_target'] == record['dominant_target']
                    if clean:
                        support.add(n)
                    if clean or candidate:
                        following.add(n)
            frontier = following
        support = sorted(support)
        if len(support) < MIN_SUPPORT_NEIGHBORS:
            rejected.append(dict(record, reason='insufficient_clean_neighbors', support=support))
            continue
        retained = [(name, w) for name, w in rows[i] if name not in controls]
        remaining = sum(w for _, w in retained)
        normalized = [(name, w / remaining) for name, w in retained]
        changes.append(dict(record, support=support, before=rows[i], after=normalized))
        rows[i] = normalized
    audit = dict(schema=1, method='small global-control weights / clean adjacent deform support',
                 max_control_fraction=MAX_CONTROL_WEIGHT, min_dominant_fraction=MIN_DOMINANT_WEIGHT,
                 min_clean_neighbors=MIN_SUPPORT_NEIGHBORS, max_support_rings=MAX_SUPPORT_RINGS, recognized_controls=sorted(controls),
                 changed_vertices=len(changes), changes=changes, rejected=rejected)
    return rows, audit


def part_evidence(audit, indices):
    """Attach concise evidence and original vertex IDs to a material report."""
    selected = set(int(i) for i in indices)
    changes = [c for c in audit['changes'] if c['vertex'] in selected]
    return dict(vertices=len(changes), source_vertices=[c['vertex'] for c in changes],
                max_removed_fraction=max((c['removed_fraction'] for c in changes), default=0),
                controls=sorted({n for c in changes for n, _ in c['control_weights']}))
