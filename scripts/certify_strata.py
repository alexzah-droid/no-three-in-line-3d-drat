#!/usr/bin/env python3
"""
Publication-grade Orbit-CNF CaDiCaL 1.9.5 + binary DRAT + drat-trim certification driver
for 3D no-three-in-line on {0..7}^3 (m=8, a_3(8), OEIS A399138).

Strictly single-threaded per worker; caller controls concurrency (max 5 workers).
"""
import argparse
import hashlib
import itertools
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import combinations

from pysat.card import CardEnc, EncType as CardEncType
from pysat.solvers import Cadical195
import pysolvers

# Working directory for Phase 2 artifacts (CNF, DRAT, logs, results.jsonl).
# Default: <repo>/scripts/drat (the sibling directory scripts/phase3 expects).
# Override with N3L_DRAT_DIR; override the checker binary with N3L_DRAT_TRIM.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DRAT_DIR = os.path.abspath(os.path.expanduser(os.environ.get("N3L_DRAT_DIR", os.path.join(SCRIPT_DIR, "drat"))))
PROOFS_DIR = os.path.join(DRAT_DIR, "proofs")
DRAT_TRIM = os.path.abspath(os.path.expanduser(os.environ.get("N3L_DRAT_TRIM") or os.path.join(DRAT_DIR, "drat-trim")))
VERIFY_3D = os.environ.get("N3L_VERIFY_3D") or next(
    (p for p in (os.path.join(SCRIPT_DIR, "verify_3d.py"), os.path.join(DRAT_DIR, "verify_3d.py"))
     if os.path.exists(p)),
    os.path.join(SCRIPT_DIR, "verify_3d.py"),
)
RESULTS_JSONL = os.path.join(DRAT_DIR, "results.jsonl")

os.makedirs(PROOFS_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Grid & O_h group algebra on {0..7}^3
# ---------------------------------------------------------------------------
def build_grid(m=8):
    coords = [(x, y, z) for x in range(m) for y in range(m) for z in range(m)]
    idx = {c: i for i, c in enumerate(coords)}
    dirs = []
    for dx in range(-(m - 1), m):
        for dy in range(-(m - 1), m):
            for dz in range(-(m - 1), m):
                if dx == 0 and dy == 0 and dz == 0:
                    continue
                if dx < 0 or (dx == 0 and dy < 0) or (dx == 0 and dy == 0 and dz < 0):
                    continue
                if math.gcd(math.gcd(abs(dx), abs(dy)), abs(dz)) == 1:
                    dirs.append((dx, dy, dz))
    lines = []
    for dx, dy, dz in dirs:
        for x in range(m):
            for y in range(m):
                for z in range(m):
                    px, py, pz = x - dx, y - dy, z - dz
                    if 0 <= px < m and 0 <= py < m and 0 <= pz < m:
                        continue
                    line = []
                    cx, cy, cz = x, y, z
                    while 0 <= cx < m and 0 <= cy < m and 0 <= cz < m:
                        line.append(idx[(cx, cy, cz)])
                        cx += dx
                        cy += dy
                        cz += dz
                    if len(line) >= 3:
                        lines.append(line)
    return coords, idx, lines


def apply_oh(e, pt):
    perm, signs = e
    return tuple(pt[perm[i]] if signs[i] == 1 else 7 - pt[perm[i]] for i in range(3))


def compose_oh(e1, e2):
    p1, s1 = e1
    p2, s2 = e2
    return (tuple(p2[p1[i]] for i in range(3)), tuple(s1[i] * s2[p1[i]] for i in range(3)))


ALL_OH = [(p, s) for p in itertools.permutations(range(3)) for s in itertools.product((1, -1), repeat=3)]
ID_OH = ((0, 1, 2), (1, 1, 1))
INV_OH = {}
for _e in ALL_OH:
    for _f in ALL_OH:
        if compose_oh(_e, _f) == ID_OH:
            INV_OH[_e] = _f
            break

# Standard generators matching Astra 6.3 / Kudriashov c07..c15, c18
G = {
    "Rz": ((0, 1, 2), (-1, -1, 1)),   # (7-x, 7-y, z)
    "Rx": ((0, 1, 2), (1, -1, -1)),   # (x, 7-y, 7-z)
    "I":  ((0, 1, 2), (-1, -1, -1)),  # (7-x, 7-y, 7-z)
    "Mx": ((0, 1, 2), (-1, 1, 1)),    # (7-x, y, z)
    "My": ((0, 1, 2), (1, -1, 1)),    # (x, 7-y, z)
    "Mz": ((0, 1, 2), (1, 1, -1)),    # (x, y, 7-z)
    "s":  ((1, 0, 2), (1, 1, 1)),     # (y, x, z)
    "d":  ((1, 0, 2), (1, 1, -1)),    # (y, x, 7-z)
    "Q":  ((1, 0, 2), (-1, 1, 1)),    # (7-y, x, z)   [C4]
    "U":  ((1, 0, 2), (-1, 1, -1)),   # (7-y, x, 7-z) [S4]
    "P":  ((1, 2, 0), (1, 1, 1)),     # (y, z, x)     [C3]
}

STRATA = {
    "C2h_axis":  {"kud": "c07", "gens": ["Rz", "I"],  "target": 96, "expected_orbs": {4: 128},       "expected_min": (252, 7908)},
    "C2h_diag":  {"kud": "c08", "gens": ["d", "I"],   "target": 96, "expected_orbs": {2: 32, 4: 112},"expected_min": (188, 8906)},
    "D2_axis":   {"kud": "c09", "gens": ["Rz", "Rx"], "target": 96, "expected_orbs": {4: 128},       "expected_min": (144, 8510)},
    "D2_diag":   {"kud": "c10", "gens": ["Rz", "d"],  "target": 96, "expected_orbs": {4: 128},       "expected_min": (128, 8516)},
    "C2v_diag":  {"kud": "c11", "gens": ["s", "Rz"],  "target": 96, "expected_orbs": {2: 64, 4: 96}, "expected_min": (320, 8244)},
    "C2v_mixed": {"kud": "c12", "gens": ["s", "Mz"],  "target": 96, "expected_orbs": {2: 32, 4: 112},"expected_min": (368, 7760)},
    "C2v_axis":  {"kud": "c13", "gens": ["Mx", "My"], "target": 96, "expected_orbs": {4: 128},       "expected_min": (432, 6576)},
    "S4":        {"kud": "c14", "gens": ["U"],        "target": 96, "expected_orbs": {4: 128},       "expected_min": (104, 8640)},
    "C4":        {"kud": "c15", "gens": ["Q"],        "target": 96, "expected_orbs": {4: 128},       "expected_min": (272, 7272)},
    "C3v":       {"kud": "c18", "gens": ["P", "s"],   "target": 95, "expected_orbs": {1: 8, 3: 56, 6: 56}, "expected_min": (284, 5996)},
}


def group_closure(gen_names):
    gens = [G[n] for n in gen_names]
    H = {ID_OH}
    q = deque([ID_OH])
    while q:
        u = q.popleft()
        for g in gens:
            v = compose_oh(g, u)
            if v not in H:
                H.add(v)
                q.append(v)
    return frozenset(H)


def normalizer(H):
    return [g for g in ALL_OH if frozenset(compose_oh(compose_oh(g, h), INV_OH[g]) for h in H) == H]


def compute_orbits(coords, idx, H):
    n = len(coords)
    visited = [False] * n
    orbits = []
    pt_to_orb = [-1] * n
    for p in range(n):
        if visited[p]:
            continue
        orb_set = {idx[apply_oh(h, coords[p])] for h in H}
        orb = sorted(orb_set)
        oid = len(orbits)
        for u in orb:
            visited[u] = True
            pt_to_orb[u] = oid
        orbits.append(orb)
    return orbits, pt_to_orb


def build_minimal_geometry(lines, pt_to_orb, seq_ge=None, top_id=None):
    """
    Build exact minimal geometry clauses on 1-based orbit vars 1..num_orbits.
    If seq_ge is an int (e.g. 6), multiplicity-1 lists of length >= seq_ge use
    CardEnc.atmost(..., bound=2, encoding=seqcounter) instead of direct ternaries.
    """
    units = set()
    binaries = set()
    ternaries = set()
    long_m1_lists = set()

    for line in lines:
        mult = Counter(pt_to_orb[p] + 1 for p in line)
        for o, c in mult.items():
            if c >= 3:
                units.add(o)
    for line in lines:
        mult = Counter(pt_to_orb[p] + 1 for p in line)
        surv = {o: c for o, c in mult.items() if o not in units}
        m2 = sorted(o for o, c in surv.items() if c == 2)
        m1 = sorted(o for o, c in surv.items() if c == 1)
        # m_i + m_j >= 3 -> pairs among m2, and pairs (m2, m1)
        for a, b in combinations(m2, 2):
            binaries.add((a, b))
        for a in m2:
            for b in m1:
                binaries.add((a, b) if a < b else (b, a))
        if len(m1) >= 3:
            if seq_ge is not None and len(m1) >= seq_ge:
                long_m1_lists.add(tuple(m1))
            else:
                for a, b, c in combinations(m1, 3):
                    ternaries.add((a, b, c))

    # Remove ternaries subsumed by binaries
    clean_ternaries = [
        (a, b, c) for (a, b, c) in sorted(ternaries)
        if (a, b) not in binaries and (a, c) not in binaries and (b, c) not in binaries
    ]
    clauses = []
    for u in sorted(units):
        clauses.append([-u])
    for a, b in sorted(binaries):
        clauses.append([-a, -b])
    for a, b, c in clean_ternaries:
        clauses.append([-a, -b, -c])

    cur_top = top_id if top_id is not None else (max(pt_to_orb) + 1)
    for m1 in sorted(long_m1_lists):
        enc = CardEnc.atmost(lits=list(m1), bound=2, top_id=cur_top, encoding=CardEncType.seqcounter)
        clauses.extend(enc.clauses)
        cur_top = max(cur_top, enc.nv)

    return clauses, cur_top, (len(units), len(binaries), len(clean_ternaries))


def build_column_compression(coords, orbits, top_id):
    """
    For groups containing Mz (C2h_axis, C2v_mixed), group orbits sharing the same
    horizontal projection {(x,y) : (x,y,z) in O}. Each group has size 4 and at most
    1 orbit can be selected. Returns (clauses, new_top, y_vars_by_weight).
    """
    groups = defaultdict(list)
    for oid, orb in enumerate(orbits):
        proj = frozenset((coords[p][0], coords[p][1]) for p in orb)
        groups[proj].append(oid + 1)

    clauses = []
    cur_top = top_id
    y_by_weight = defaultdict(list)
    for proj in sorted(groups.keys(), key=lambda s: sorted(s)):
        xs = sorted(groups[proj])
        assert len(xs) == 4, f"Expected 4 orbits per column group, got {len(xs)}"
        w = len(orbits[xs[0] - 1])
        assert all(len(orbits[x - 1]) == w for x in xs)
        cur_top += 1
        y = cur_top
        # y <-> OR(xs): (-y v x1 v x2 v x3 v x4) and (-xi v y)
        clauses.append([-y] + xs)
        for x in xs:
            clauses.append([-x, y])
        y_by_weight[w].append(y)
    return clauses, cur_top, y_by_weight


def build_anchor_binaries(coords, idx, H, pt_to_orb, anchor_pt=(0, 1, 2)):
    """
    Sound normalizer symmetry breaking:
    A = H(anchor_pt) has trivial stabilizer in O_h, so q = [N(H):H] distinct normalizer images.
    Add (-x_B v x_A) for all B in N(H)A  {A}.
    """
    N = normalizer(H)
    A = pt_to_orb[idx[anchor_pt]] + 1
    imgs = sorted({pt_to_orb[idx[apply_oh(g, anchor_pt)]] + 1 for g in N})
    q = len(N) // len(H)
    assert len(imgs) == q, f"Expected {q} normalizer images of {anchor_pt}, got {len(imgs)}"
    return [[-B, A] for B in imgs if B != A]


def verify_c2v_axis_layer_bound(coords, orbits):
    """Independently check all 4!=24 4-orbit selections in z=0 layer of C2v_axis have collinear triples."""
    layer0 = [oid for oid, orb in enumerate(orbits) if all(coords[p][2] == 0 for p in orb)]
    assert len(layer0) == 16
    # Map by folded (min(x,7-x), min(y,7-y))
    by_rc = {}
    for oid in layer0:
        x, y, _ = coords[orbits[oid][0]]
        rc = (min(x, 7 - x), min(y, 7 - y))
        by_rc[rc] = oid
    assert len(by_rc) == 16
    for perm in itertools.permutations(range(4)):
        pts = []
        for r, c in enumerate(perm):
            pts.extend(coords[p] for p in orbits[by_rc[(r, c)]])
        collinear = 0
        for (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) in combinations(pts, 3):
            if (x2 - x1) * (y3 - y1) == (y2 - y1) * (x3 - x1):
                collinear += 1
        assert collinear >= 8, f"Expected >=8 collinear triples for perm {perm}, got {collinear}"


def enumerate_c4_layer_patterns(coords, idx, orbits, pt_to_orb, H):
    """
    Independently enumerate all admissible 4-orbit patterns in layer z=0 of C4,
    and reduce all 64 (z, pattern) pairs modulo N_{O_h}(C4) to 16 representatives.
    """
    layer0 = [oid + 1 for oid, orb in enumerate(orbits) if all(coords[p][2] == 0 for p in orb)]
    assert len(layer0) == 16

    def valid_pts(pts):
        for (x1, y1, _), (x2, y2, _), (x3, y3, _) in combinations(pts, 3):
            if (x2 - x1) * (y3 - y1) == (y2 - y1) * (x3 - x1):
                return False
        return True

    # Build valid 4-orbit patterns in z=0 using backtracking
    # First check pairwise valid
    pair_ok = {}
    for a, b in combinations(layer0, 2):
        pts = [coords[p] for p in orbits[a - 1]] + [coords[p] for p in orbits[b - 1]]
        pair_ok[(a, b)] = valid_pts(pts)

    patterns_z0 = []
    for a, b, c, d in combinations(layer0, 4):
        if not (pair_ok[(a, b)] and pair_ok[(a, c)] and pair_ok[(a, d)] and
                pair_ok[(b, c)] and pair_ok[(b, d)] and pair_ok[(c, d)]):
            continue
        pts = []
        for oid in (a, b, c, d):
            pts.extend(coords[p] for p in orbits[oid - 1])
        if valid_pts(pts):
            patterns_z0.append((a, b, c, d))

    assert len(patterns_z0) == 8, f"Expected 8 valid 4-orbit patterns in C4 z=0, got {len(patterns_z0)}"

    # Lift to all 8 z-layers (64 pairs total)
    all_64 = set()
    for z in range(8):
        for pat in patterns_z0:
            shifted = tuple(sorted(
                pt_to_orb[idx[(coords[orbits[o - 1][0]][0], coords[orbits[o - 1][0]][1], z)]] + 1
                for o in pat
            ))
            all_64.add(shifted)
    assert len(all_64) == 64

    # Reduce modulo N_{O_h}(C4)
    N = normalizer(H)
    reps = []
    covered = set()
    for pat in sorted(all_64):
        if pat in covered:
            continue
        reps.append(pat)
        for g in N:
            img = tuple(sorted(pt_to_orb[idx[apply_oh(g, coords[orbits[o - 1][0]])]] + 1 for o in pat))
            covered.add(img)
    assert covered == all_64, "Normalizer reduction did not cover all 64 C4 layer patterns!"
    assert len(reps) == 16, f"Expected 16 C4 pattern reps, got {len(reps)}"
    return reps


# ---------------------------------------------------------------------------
# Case generation for all 10 strata
# ---------------------------------------------------------------------------
def build_cases_for_stratum(name, coords, idx, lines):
    spec = STRATA[name]
    H = group_closure(spec["gens"])
    orbits, pt_to_orb = compute_orbits(coords, idx, H)
    orb_dist = dict(sorted(Counter(len(o) for o in orbits).items()))
    assert orb_dist == spec["expected_orbs"], f"{name}: orb_dist {orb_dist} != {spec['expected_orbs']}"
    num_orbs = len(orbits)

    # Verify minimal geometry fingerprint
    geom_direct, _, (nu, nb, nt) = build_minimal_geometry(lines, pt_to_orb, seq_ge=None, top_id=num_orbs)
    assert nu == 0 and (nb, nt) == spec["expected_min"], (
        f"{name}: geom {(nu, nb, nt)} != (0, {spec['expected_min']})"
    )

    cases = []

    if name == "C2v_axis":
        verify_c2v_axis_layer_bound(coords, orbits)
        clauses = list(geom_direct)
        cur_top = num_orbs
        for z in range(8):
            lvars = [oid + 1 for oid, orb in enumerate(orbits) if all(coords[p][2] == z for p in orb)]
            assert len(lvars) == 16
            enc = CardEnc.atleast(lits=lvars, bound=3, top_id=cur_top, encoding=CardEncType.totalizer)
            clauses.extend(enc.clauses)
            cur_top = max(cur_top, enc.nv)
        cases.append({
            "case_id": "c13_C2v_axis_layer3",
            "stratum": name, "kud": "c13", "branch": "exact_3_per_layer",
            "target_k": 96, "num_orbs": num_orbs, "nv": cur_top, "clauses": clauses,
            "orbits": orbits, "sym_break": "none (layer cap<=3 forces 3/layer)",
        })

    elif name == "C2h_axis":
        clauses = list(geom_direct)
        col_cl, cur_top, y_by_w = build_column_compression(coords, orbits, num_orbs)
        clauses.extend(col_cl)
        y4 = y_by_w[4]
        assert len(y4) == 32
        enc = CardEnc.atleast(lits=y4, bound=24, top_id=cur_top, encoding=CardEncType.totalizer)
        clauses.extend(enc.clauses)
        cur_top = max(cur_top, enc.nv)
        cases.append({
            "case_id": "c07_C2h_axis_colcomp",
            "stratum": name, "kud": "c07", "branch": "col_comp_32_ge_24",
            "target_k": 96, "num_orbs": num_orbs, "nv": cur_top, "clauses": clauses,
            "orbits": orbits, "sym_break": "none (32 compressed columns)",
        })

    elif name == "C2v_mixed":
        geom_seq, cur_top_base, _ = build_minimal_geometry(lines, pt_to_orb, seq_ge=6, top_id=num_orbs)
        col_cl, cur_top_col, y_by_w = build_column_compression(coords, orbits, cur_top_base)
        y4, y2 = y_by_w[4], y_by_w[2]
        assert len(y4) == 28 and len(y2) == 8
        # Hardest branch first: b=6,4,2,0,8
        for b in [6, 4, 2, 0, 8]:
            a = 24 - b // 2
            clauses = list(geom_seq) + list(col_cl)
            cur_top = cur_top_col
            enc4 = CardEnc.atleast(lits=y4, bound=a, top_id=cur_top, encoding=CardEncType.seqcounter)
            clauses.extend(enc4.clauses)
            cur_top = max(cur_top, enc4.nv)
            if b > 0:
                enc2 = CardEnc.atleast(lits=y2, bound=b, top_id=cur_top, encoding=CardEncType.seqcounter)
                clauses.extend(enc2.clauses)
                cur_top = max(cur_top, enc2.nv)
            cases.append({
                "case_id": f"c12_C2v_mixed_b{b}_a{a}",
                "stratum": name, "kud": "c12", "branch": f"b={b},a={a}",
                "target_k": 96, "num_orbs": num_orbs, "nv": cur_top, "clauses": clauses,
                "orbits": orbits, "sym_break": "none (column comp + weight branch)",
            })

    elif name == "C4":
        reps = enumerate_c4_layer_patterns(coords, idx, orbits, pt_to_orb, H)
        # Branch 0: >= 3 in every z-layer
        clauses0 = list(geom_direct)
        cur_top = num_orbs
        for z in range(8):
            lvars = [oid + 1 for oid, orb in enumerate(orbits) if all(coords[p][2] == z for p in orb)]
            assert len(lvars) == 16
            enc = CardEnc.atleast(lits=lvars, bound=3, top_id=cur_top, encoding=CardEncType.totalizer)
            clauses0.extend(enc.clauses)
            cur_top = max(cur_top, enc.nv)
        cases.append({
            "case_id": "c15_C4_all_layers_ge3",
            "stratum": name, "kud": "c15", "branch": "all_layers_ge3",
            "target_k": 96, "num_orbs": num_orbs, "nv": cur_top, "clauses": clauses0,
            "orbits": orbits, "sym_break": "none (case 0 of layer-4 cover)",
        })
        # Branches 1..16: fixed 4-orbit pattern reps + global totalizer >= 24
        all_vars = list(range(1, num_orbs + 1))
        for ridx, pat in enumerate(reps, 1):
            clauses = list(geom_direct)
            for o in pat:
                clauses.append([o])
            enc = CardEnc.atleast(lits=all_vars, bound=24, top_id=num_orbs, encoding=CardEncType.totalizer)
            clauses.extend(enc.clauses)
            cases.append({
                "case_id": f"c15_C4_pat{ridx:02d}",
                "stratum": name, "kud": "c15", "branch": f"fixed_pat={list(pat)}",
                "target_k": 96, "num_orbs": num_orbs, "nv": max(num_orbs, enc.nv), "clauses": clauses,
                "orbits": orbits, "sym_break": "N(C4) reduction to 16 layer-4 reps",
            })

    elif name == "C3v":
        v1 = [oid + 1 for oid, orb in enumerate(orbits) if len(orb) == 1]
        v3 = [oid + 1 for oid, orb in enumerate(orbits) if len(orb) == 3]
        v6 = [oid + 1 for oid, orb in enumerate(orbits) if len(orb) == 6]
        assert len(v1) == 8 and len(v3) == 56 and len(v6) == 56
        # Family 1: s=2 exact-95 cover: t in [1,3,5,7,9,11,13], u >= (31-t)//2
        for t in [7, 5, 9, 3, 11, 1, 13]:
            u = (31 - t) // 2
            clauses = list(geom_direct)
            cur_top = num_orbs
            enc_s = CardEnc.equals(lits=v1, bound=2, top_id=cur_top, encoding=CardEncType.totalizer)
            clauses.extend(enc_s.clauses)
            cur_top = max(cur_top, enc_s.nv)
            enc_t = CardEnc.atleast(lits=v3, bound=t, top_id=cur_top, encoding=CardEncType.seqcounter)
            clauses.extend(enc_t.clauses)
            cur_top = max(cur_top, enc_t.nv)
            enc_u = CardEnc.atleast(lits=v6, bound=u, top_id=cur_top, encoding=CardEncType.seqcounter)
            clauses.extend(enc_u.clauses)
            cur_top = max(cur_top, enc_u.nv)
            cases.append({
                "case_id": f"c18_C3v_s2_t{t}_u{u}",
                "stratum": name, "kud": "c18", "branch": f"s=2,t>={t},u>={u}",
                "target_k": 95, "num_orbs": num_orbs, "nv": cur_top, "clauses": clauses,
                "orbits": orbits, "sym_break": "none (exact-95 plane-bound cover)",
            })
        # Family 2: s=0 >=96 cover: t in [0,2,4,6,8,10,12,14,16], u >= (32-t)//2
        for t in [8, 6, 10, 4, 12, 2, 14, 0, 16]:
            u = (32 - t) // 2
            clauses = list(geom_direct) + [[-x] for x in v1]
            cur_top = num_orbs
            if t > 0:
                enc_t = CardEnc.atleast(lits=v3, bound=t, top_id=cur_top, encoding=CardEncType.seqcounter)
                clauses.extend(enc_t.clauses)
                cur_top = max(cur_top, enc_t.nv)
            enc_u = CardEnc.atleast(lits=v6, bound=u, top_id=cur_top, encoding=CardEncType.seqcounter)
            clauses.extend(enc_u.clauses)
            cur_top = max(cur_top, enc_u.nv)
            cases.append({
                "case_id": f"c18_C3v_s0_t{t}_u{u}",
                "stratum": name, "kud": "c18", "branch": f"s=0,t>={t},u>={u}",
                "target_k": 96, "num_orbs": num_orbs, "nv": cur_top, "clauses": clauses,
                "orbits": orbits, "sym_break": "none (s=0 >=96 plane-bound cover)",
            })

    elif name in ("D2_axis", "S4", "D2_diag"):
        anchors = build_anchor_binaries(coords, idx, H, pt_to_orb, anchor_pt=(0, 1, 2))
        clauses = list(geom_direct) + anchors
        all_vars = list(range(1, num_orbs + 1))
        enc = CardEnc.atleast(lits=all_vars, bound=24, top_id=num_orbs, encoding=CardEncType.totalizer)
        clauses.extend(enc.clauses)
        kud = spec["kud"]
        cases.append({
            "case_id": f"{kud}_{name}_tot_anc",
            "stratum": name, "kud": kud, "branch": f"ge24+{len(anchors)}_anchors",
            "target_k": 96, "num_orbs": num_orbs, "nv": max(num_orbs, enc.nv), "clauses": clauses,
            "orbits": orbits, "sym_break": f"{len(anchors)} normalizer anchor binaries on H(0,1,2)",
        })

    elif name in ("C2h_diag", "C2v_diag"):
        anchors = build_anchor_binaries(coords, idx, H, pt_to_orb, anchor_pt=(0, 1, 2))
        v4 = [oid + 1 for oid, orb in enumerate(orbits) if len(orb) == 4]
        v2 = [oid + 1 for oid, orb in enumerate(orbits) if len(orb) == 2]
        kud = spec["kud"]
        # Order: fastest extremes first to test/certify quickly, plus published-witness neighborhoods
        if name == "C2h_diag":
            b_list = [0, 8, 6, 4, 2]
        else:
            b_list = [0, 16, 2, 14, 10, 8, 6, 12, 4]
        for b in b_list:
            a = 24 - b // 2
            clauses = list(geom_direct) + anchors
            cur_top = num_orbs
            enc4 = CardEnc.atleast(lits=v4, bound=a, top_id=cur_top, encoding=CardEncType.totalizer)
            clauses.extend(enc4.clauses)
            cur_top = max(cur_top, enc4.nv)
            if b > 0:
                enc2 = CardEnc.atleast(lits=v2, bound=b, top_id=cur_top, encoding=CardEncType.totalizer)
                clauses.extend(enc2.clauses)
                cur_top = max(cur_top, enc2.nv)
            cases.append({
                "case_id": f"{kud}_{name}_b{b}_a{a}",
                "stratum": name, "kud": kud, "branch": f"b={b},a={a}",
                "target_k": 96, "num_orbs": num_orbs, "nv": cur_top, "clauses": clauses,
                "orbits": orbits, "sym_break": f"{len(anchors)} normalizer anchor binaries on H(0,1,2)",
            })

    return cases


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_one_case(args):
    case_meta, clauses, orbits, coords, solve_timeout, verify_timeout = args
    cid = case_meta["case_id"]
    cnf_path = os.path.join(PROOFS_DIR, f"{cid}.cnf")
    drat_path = os.path.join(PROOFS_DIR, f"{cid}.drat")
    log_path = os.path.join(PROOFS_DIR, f"{cid}.verify.log")

    nv = case_meta["nv"]
    nc = len(clauses)

    # Write DIMACS CNF
    with open(cnf_path, "w") as f:
        f.write(f"p cnf {nv} {nc}\n")
        for cl in clauses:
            f.write(" ".join(map(str, cl)) + " 0\n")

    # Solve with Cadical195 + binary DRAT proof
    t0 = time.monotonic()
    timed_out = False
    solver = Cadical195(with_proof=True)
    solver.append_formula(clauses)

    def _alarm_handler(signum, frame):
        nonlocal timed_out
        timed_out = True
        solver.interrupt()

    old_handler = signal.signal(signal.SIGALRM, _alarm_handler)
    if solve_timeout > 0:
        signal.alarm(int(solve_timeout))

    try:
        res = solver.solve_limited(expect_interrupt=True)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)

    solve_sec = round(time.monotonic() - t0, 3)
    stats = solver.accum_stats()

    record = {
        "case_id": cid,
        "stratum": case_meta["stratum"],
        "kud": case_meta["kud"],
        "branch": case_meta["branch"],
        "target_k": case_meta["target_k"],
        "sym_break": case_meta["sym_break"],
        "nv": nv,
        "nc": nc,
        "solve_sec": solve_sec,
        "conflicts": stats.get("conflicts", 0),
        "status": "TIMEOUT",
        "verify_sec": None,
        "verified": False,
        "drat_bytes": 0,
        "cnf_path": cnf_path,
        "drat_path": None,
        "cnf_sha256": sha256_file(cnf_path),
        "drat_sha256": None,
    }

    if res is False:
        record["status"] = "UNSAT"
        pysolvers.flushpr(solver.prfp)
        solver.prfile.seek(0)
        with open(drat_path, "wb") as out:
            shutil.copyfileobj(solver.prfile, out)
        solver.delete()
        record["drat_path"] = drat_path
        record["drat_bytes"] = os.path.getsize(drat_path)
        record["drat_sha256"] = sha256_file(drat_path)

        # Independent drat-trim verification
        tv0 = time.monotonic()
        try:
            vr = subprocess.run(
                [DRAT_TRIM, cnf_path, drat_path, "-i"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=verify_timeout,
            )
            record["verify_sec"] = round(time.monotonic() - tv0, 3)
            with open(log_path, "w") as lf:
                lf.write(vr.stdout)
            lines_out = [ln.strip() for ln in vr.stdout.splitlines()]
            if vr.returncode == 0 and "s VERIFIED" in lines_out:
                record["verified"] = True
            else:
                record["status"] = f"VERIFY_FAILED(rc={vr.returncode})"
        except subprocess.TimeoutExpired:
            record["verify_sec"] = round(time.monotonic() - tv0, 3)
            record["status"] = "VERIFY_TIMEOUT"

    elif res is True:
        model = solver.get_model()
        solver.delete()
        record["status"] = "SAT"
        num_orbs = case_meta["num_orbs"]
        sol_pts = []
        for lit in model:
            if 1 <= lit <= num_orbs:
                for p in orbits[lit - 1]:
                    sol_pts.append(coords[p])
        sol_pts = sorted(set(sol_pts))
        k_found = len(sol_pts)
        sol_path = os.path.join(DRAT_DIR, f"best_a3_8_{k_found}.json")
        with open(sol_path, "w") as sf:
            json.dump({"m": 8, "size": k_found, "points": [list(p) for p in sol_pts]}, sf, indent=2)
        vr = subprocess.run([sys.executable, VERIFY_3D, sol_path], capture_output=True, text=True)
        record["sat_k"] = k_found
        record["sat_path"] = sol_path
        record["sat_verify"] = vr.stdout.strip()
        record["verified"] = (vr.returncode == 0)
    else:
        solver.delete()
        record["status"] = "TIMEOUT"

    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strata", nargs="+", required=True)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--solve-timeout", type=int, default=600)
    ap.add_argument("--verify-timeout", type=int, default=600)
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()

    assert 1 <= args.workers <= 5, "STRICT BUDGET: max 5 workers!"
    coords, idx, lines = build_grid(8)

    all_cases = []
    for s in args.strata:
        cs = build_cases_for_stratum(s, coords, idx, lines)
        print(f"[BUILD] {s} ({STRATA[s]['kud']}): {len(cs)} cases OK", flush=True)
        all_cases.extend(cs)

    if args.check_only:
        print(f"[CHECK-ONLY] All {len(all_cases)} cases verified mathematically.")
        return

    # Load already-verified case_ids so restarts are idempotent
    def fresh_cnf_sha(c):
        h = hashlib.sha256()
        h.update(f"p cnf {c['nv']} {len(c['clauses'])}\n".encode())
        for cl in c["clauses"]:
            h.update((" ".join(map(str, cl)) + " 0\n").encode())
        return h.hexdigest()

    wanted = {c["case_id"]: c for c in all_cases}
    done_ok = set()
    if os.path.exists(RESULTS_JSONL):
        with open(RESULTS_JSONL) as f:
            for ln in f:
                if not ln.strip():
                    continue
                rec = json.loads(ln)
                # Only validated UNSAT certificates are reused; SAT/other records are re-run.
                if not (rec.get("verified") and rec.get("status") == "UNSAT"):
                    continue
                if True:
                    # Only trust a cached UNSAT if its proof artifacts are present and match.
                    cnf_p = os.path.join(PROOFS_DIR, f"{rec['case_id']}.cnf")
                    drat_p = os.path.join(PROOFS_DIR, f"{rec['case_id']}.drat")
                    log_p = os.path.join(PROOFS_DIR, f"{rec['case_id']}.verify.log")
                    if not all(os.path.exists(p) for p in (cnf_p, drat_p, log_p)):
                        continue
                    if sha256_file(cnf_p) != rec.get("cnf_sha256") or sha256_file(drat_p) != rec.get("drat_sha256"):
                        continue
                    case = wanted.get(rec["case_id"])
                    if case is None or fresh_cnf_sha(case) != rec.get("cnf_sha256"):
                        continue
                    with open(log_p) as lf:
                        if "s VERIFIED" not in lf.read().splitlines():
                            continue
                done_ok.add(rec["case_id"])

    todo = [c for c in all_cases if c["case_id"] not in done_ok]
    print(f"[RUN] {len(todo)}/{len(all_cases)} cases to run on {args.workers} workers "
          f"(solve_timeout={args.solve_timeout}s, verify_timeout={args.verify_timeout}s)", flush=True)

    tasks = []
    for c in todo:
        meta = {k: v for k, v in c.items() if k not in ("clauses", "orbits")}
        tasks.append((meta, c["clauses"], c["orbits"], coords, args.solve_timeout, args.verify_timeout))

    t_start = time.monotonic()
    failed = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(run_one_case, t) for t in tasks]
        for fut in as_completed(futs):
            rec = fut.result()
            with open(RESULTS_JSONL, "a") as out:
                out.write(json.dumps(rec) + "\n")
            if not rec.get("verified"):
                failed.append(f"{rec['case_id']}:{rec['status']}")
            mb = rec["drat_bytes"] / (1024 * 1024)
            print(
                f"[DONE {time.monotonic()-t_start:6.1f}s] {rec['case_id']:26s} "
                f"{rec['status']:8s} verified={str(rec['verified']):5s} "
                f"solve={rec['solve_sec']:6.2f}s verify={str(rec['verify_sec']):>6s}s "
                f"drat={mb:6.2f}MB conflicts={rec['conflicts']}",
                flush=True,
            )
    if failed:
        sys.exit(f"[FAIL] {len(failed)} case(s) not verified: {', '.join(failed)}")


if __name__ == "__main__":
    main()
