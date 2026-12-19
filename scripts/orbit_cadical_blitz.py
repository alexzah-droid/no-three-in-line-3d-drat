#!/usr/bin/env python3
"""
Pure CardEnc Orbit-CNF CaDiCaL 1.9.5 attack (no pindakaas needed!).
Handles weighted orbits by scaling GCD of weights and duplicating literals via alias vars.
"""
import os
import json
import math
import sys
import threading
import time
from collections import deque
from itertools import combinations
from pysat.solvers import Cadical195
from pysat.card import CardEnc, EncType as CardEncType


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


def closure_orbits(coords, idx, gens):
    n = len(coords)
    visited = [False] * n
    orbits = []
    pt_to_orb = [-1] * n
    for p in range(n):
        if visited[p]:
            continue
        q = deque([p])
        visited[p] = True
        orb = []
        while q:
            u = q.popleft()
            orb.append(u)
            x, y, z = coords[u]
            for g in gens:
                v = idx[g(x, y, z)]
                if not visited[v]:
                    visited[v] = True
                    q.append(v)
        oid = len(orbits)
        for u in orb:
            pt_to_orb[u] = oid
        orbits.append(orb)
    return orbits, pt_to_orb


def verify_exact(coords, sol_ids):
    pts = [coords[p] for p in sol_ids]
    if len(set(pts)) != len(pts):
        return False
    for (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) in combinations(pts, 3):
        dx1, dy1, dz1 = x2 - x1, y2 - y1, z2 - z1
        dx2, dy2, dz2 = x3 - x1, y3 - y1, z3 - z1
        if (dy1 * dz2 - dz1 * dy2 == 0 and
            dz1 * dx2 - dx1 * dz2 == 0 and
            dx1 * dy2 - dy1 * dx2 == 0):
            return False
    return True


def save_sol(coords, sol_ids, path):
    pts = sorted(coords[p] for p in sol_ids)
    with open(path, "w") as f:
        json.dump({"m": 8, "size": len(pts), "points": [list(p) for p in pts]}, f, indent=2)


def main():
    mode = sys.argv[1]
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
    t0 = time.time()
    coords, idx, lines = build_grid(8)
    m1 = 7
    g_s = lambda x, y, z: (y, x, z)
    g_d = lambda x, y, z: (y, x, m1 - z)
    g_Rz = lambda x, y, z: (m1 - x, m1 - y, z)
    g_Rx = lambda x, y, z: (x, m1 - y, m1 - z)
    g_I = lambda x, y, z: (m1 - x, m1 - y, m1 - z)
    g_S4 = lambda x, y, z: (m1 - y, x, m1 - z)
    g_C4 = lambda x, y, z: (m1 - y, x, z)
    g_C3 = lambda x, y, z: (y, z, x)

    cfg = {
        "C3v": ([g_C3, g_s], 95, {1: 2}),
        "C2h_diag": ([g_d, g_I], 96, None),
        "C2v_diag": ([g_s, g_Rz], 96, None),
        "D2_diag": ([g_Rz, g_d], 96, None),
        "D2_axis": ([g_Rz, g_Rx], 96, None),
        "S4": ([g_S4], 96, None),
        "C4": ([g_C4], 96, None),
        "C2h_axis": ([g_Rz, g_I], 96, None),
    }
    gens, target_k, exact_sz = cfg[mode]
    orbits, pt_to_orb = closure_orbits(coords, idx, gens)
    no = len(orbits)

    clauses = set()
    for line in lines:
        for a, b, c in combinations(line, 3):
            lits = tuple(sorted({-(pt_to_orb[a] + 1), -(pt_to_orb[b] + 1), -(pt_to_orb[c] + 1)}))
            clauses.add(lits)

    solver = Cadical195()
    for cl in clauses:
        solver.add_clause(list(cl))

    top_id = no
    rem_k = target_k
    fixed_sizes = set()
    if exact_sz:
        for sz, cnt in exact_sz.items():
            fixed_sizes.add(sz)
            rem_k -= sz * cnt
            sz_lits = [i + 1 for i, o in enumerate(orbits) if len(o) == sz]
            cnf_eq = CardEnc.equals(lits=sz_lits, bound=cnt, top_id=top_id, encoding=CardEncType.totalizer)
            top_id = max(top_id, cnf_eq.nv)
            for cl in cnf_eq.clauses:
                solver.add_clause(cl)

    rem_orbs = [(i + 1, len(o)) for i, o in enumerate(orbits) if len(o) not in fixed_sizes]
    g = 0
    for _, w in rem_orbs:
        g = math.gcd(g, w)
    scaled_bound = (rem_k + g - 1) // g
    card_lits = []
    for lit, w in rem_orbs:
        mult = w // g
        card_lits.append(lit)
        for _ in range(mult - 1):
            top_id += 1
            alias = top_id
            solver.add_clause([-lit, alias])
            solver.add_clause([lit, -alias])
            card_lits.append(alias)

    cnf = CardEnc.atleast(lits=card_lits, bound=scaled_bound, top_id=top_id, encoding=CardEncType.totalizer)
    top_id = max(top_id, cnf.nv)
    for cl in cnf.clauses:
        solver.add_clause(cl)

    print(f"[orbit_cadical {mode}] vars={no} clauses={len(clauses)} card_lits={len(card_lits)}>={scaled_bound} (build {time.time()-t0:.2f}s)", flush=True)

    timer = threading.Timer(secs, solver.interrupt)
    timer.start()
    res = solver.solve_limited(expect_interrupt=True)
    timer.cancel()
    dt = time.time() - t0
    print(f"[orbit_cadical {mode}] -> {res} in {dt:.2f}s", flush=True)

    if res is True:
        model = set(v for v in solver.get_model() if v > 0)
        sol = []
        for i, orb in enumerate(orbits):
            if (i + 1) in model:
                sol.extend(orb)
        if verify_exact(coords, sol):
            out_dir = os.environ.get("N3L_OUT_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "drat"))
            os.makedirs(out_dir, exist_ok=True)
            out_p = os.path.join(out_dir, f"best_a3_8_{len(sol)}.json")
            save_sol(coords, sol, out_p)
            save_sol(coords, sol, os.path.join(out_dir, "best_a3_8.json"))
            print(f"[orbit_cadical {mode}] *** VERIFIED WORLD RECORD K={len(sol)}! *** -> {out_p}", flush=True)
    solver.delete()


if __name__ == "__main__":
    main()
