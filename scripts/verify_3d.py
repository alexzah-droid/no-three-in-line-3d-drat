#!/usr/bin/env python3
"""
Independent zero-dependency verifier for 3D no-three-in-line configurations on {0..m-1}^3.
Checks exact bounds, distinctness, and exact integer cross product (p2-p1) x (p3-p1) != (0,0,0)
for ALL C(|S|, 3) unordered triples.
"""
import json
import sys
from itertools import combinations

def verify_file(path):
    with open(path) as f:
        data = json.load(f)
    m = data["m"]
    pts = [tuple(p) for p in data["points"]]
    assert len(pts) == data["size"], f"Size mismatch: {len(pts)} vs {data['size']}"
    assert len(set(pts)) == len(pts), "Duplicate points found!"
    for x, y, z in pts:
        assert isinstance(x, int) and isinstance(y, int) and isinstance(z, int), f"Non-int: {(x,y,z)}"
        assert 0 <= x < m and 0 <= y < m and 0 <= z < m, f"Out of bounds [0,{m}): {(x,y,z)}"

    checked = 0
    for (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) in combinations(pts, 3):
        dx1, dy1, dz1 = x2 - x1, y2 - y1, z2 - z1
        dx2, dy2, dz2 = x3 - x1, y3 - y1, z3 - z1
        if (dy1 * dz2 - dz1 * dy2 == 0 and
            dz1 * dx2 - dx1 * dz2 == 0 and
            dx1 * dy2 - dy1 * dx2 == 0):
            raise AssertionError(f"Collinear triple: {(x1,y1,z1)}, {(x2,y2,z2)}, {(x3,y3,z3)}")
        checked += 1

    pt_set = set(pts)
    sym_xy = all((y, x, z) in pt_set for x, y, z in pts)
    sym_ci = all((m-1-x, m-1-y, m-1-z) in pt_set for x, y, z in pts)
    print(f"VERIFIED: {path} -> m={m}, |S|={len(pts)}, checked={checked} triples, 0 collinear (sym_xy={sym_xy}, sym_Ci={sym_ci})")

if __name__ == "__main__":
    for p in sys.argv[1:]:
        verify_file(p)
