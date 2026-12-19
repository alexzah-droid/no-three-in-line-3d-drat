"""Generate deterministic, standalone CNFs. Orbit numbers agree with Phase 2."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import sys
from pysat.card import CardEnc, EncType

import os
HERE = Path(__file__).resolve().parent
# Phase 2 artifact directory (b0 proof, results.jsonl, drat-trim). Same default as certify_strata.py.
DRAT_DIR = Path(os.environ.get("N3L_DRAT_DIR", HERE.parent / "drat")).expanduser().resolve()
# Repository scripts take precedence over any copies inside the artifact directory.
for p in (str(HERE.parent), str(HERE)):
    if p in sys.path:
        sys.path.remove(p)
sys.path[:0] = [str(HERE), str(HERE.parent)]
sys.path.append(str(DRAT_DIR))  # legacy layout fallback only
import certify_strata as cs

pts, idx, lines = cs.build_grid(8)


class Geometry:
    def __init__(self, k):
        spec = cs.STRATA[{11: 'C2v_diag', 8: 'C2h_diag'}[k]]
        H = cs.group_closure(spec['gens'])
        self.orbs, self.mp = cs.compute_orbits(pts, idx, H)
        self.n = len(self.orbs)
        self.f, _, fingerprint = cs.build_minimal_geometry(lines, self.mp)
        assert Counter(map(len, self.orbs)) == spec['expected_orbs']
        assert fingerprint == (0, *spec['expected_min'])
        self.rep = {i: pts[o[0]] for i, o in enumerate(self.orbs, 1)}
        self.B = [i for i, (x, y, z) in self.rep.items() if x+y == 7]
        self.D = [i for i, (x, y, z) in self.rep.items() if x == y]
        self.A = [i for i in self.rep if i not in self.B + self.D]
        N = cs.normalizer(H)
        for g in (['Mz', 'My'] if k == 11 else ['Mz']):
            assert cs.G[g] in N

    def patterns(self, vs):
        """Enumerate all allowed subsets by testing each new orbit against earlier ones."""
        vs = sorted(vs)
        pool = set(vs)
        forbidden = defaultdict(list)
        for cl in self.f:
            t = {-i for i in cl}
            if t <= pool:
                forbidden[max(t)].append(t - {max(t)})

        def rec(start, chosen):
            yield chosen
            for j in range(start, len(vs)):
                v = vs[j]
                if not any(t <= chosen for t in forbidden[v]):
                    yield from rec(j+1, chosen | {v})
        return rec(0, frozenset())

    def flip(self, S, g):
        return frozenset(self.mp[idx[cs.apply_oh(cs.G[g], self.rep[i])]]+1 for i in S)


class Formula:
    def __init__(self, geom):
        self.f = geom.f.copy()
        self.n = geom.n

    def var(self):
        self.n += 1
        return self.n

    def atleast(self, vs, b):
        if b <= 0:
            return
        enc = CardEnc.atleast(vs, b, top_id=self.n, encoding=EncType.totalizer)
        self.f.extend(enc.clauses)
        self.n = max(self.n, enc.nv)

    def present(self, vs):
        u = self.var()
        self.f.append([-u] + vs)
        self.f.extend([[-i, u] for i in vs])
        return u

    def merge(self, L, R, cap):
        """Unary lower-bound witnesses. True O[t-1] requires at least t inputs.
        Assigning actual (capped) thresholds always extends the input."""
        O = [self.var() for _ in range(min(cap, len(L)+len(R)))]
        for i in range(len(L)+1):
            for j in range(len(R)+1):
                if i+j < len(O):
                    self.f.append([-O[i+j]] + L[i:i+1] + R[j:j+1])
        self.f.extend([[-y, x] for x, y in zip(O, O[1:])])
        return O

    def count(self, vs, cap):
        if len(vs) <= 1:
            return vs
        m = len(vs)//2
        return self.merge(self.count(vs[:m], cap), self.count(vs[m:], cap), cap)

    def dimacs(self, path=()):
        clauses = self.f + [[lit] for lit in path]
        return (f'p cnf {self.n} {len(clauses)}\n' +
                ''.join(' '.join(map(str, cl)) + ' 0\n' for cl in clauses)).encode()


@lru_cache(None)
def geometry(k):
    return Geometry(k)


@lru_cache(None)
def layers():
    g = geometry(11)
    assert all(len({pts[j][2] for j in o}) == 1 for o in g.orbs)
    ans = []
    for z in range(8):
        A, B, D = ([i for i in vs if g.rep[i][2] == z] for vs in (g.A, g.B, g.D))
        patterns = list(g.patterns(A + B + D))
        assert list(map(len, (A, B, D))) == [12, 4, 4]
        for s in patterns:
            a, b, d = (len(s.intersection(V)) for V in (A, B, D))
            assert a <= 3 and b <= 1 and d <= 1 and 2*a+b+d <= 7
        full = [s for s in patterns if sum(len(g.orbs[i-1]) for i in s) == 14]
        assert len(full) == 20
        chosen = [s for s in full if s.intersection(B)]
        assert len(chosen) == 10 and set(chosen) | {g.flip(s, 'My') for s in chosen} == set(full)
        ans.append((A, B, D, full, chosen))
    for z in range(4):
        assert {g.flip(s, 'Mz') for s in ans[z][3]} == set(ans[7-z][3])
    return ans


def c11_cases():
    yield 'c11_flat', (-1, None)
    for r in range(4):
        if r < 2:
            for j in range(10):
                yield f'c11_r{r}_p{j:02}', (r, j)
        else:
            yield f'c11_r{r}', (r, None)


def c11(r, pat):
    """Flat or nearest 14-point layer at z=r, with its size-2 orbit on x+y=7."""
    q = Formula(geometry(11))
    all_units = []
    for z, (A, B, D, full, chosen) in enumerate(layers()):
        o = q.count(A, 3)
        u, w = q.present(B), q.present(D)
        q.f.append([-o[2], -u, -w])
        if r < 0:
            # At 12 points either three fours, or two fours and both diagonals.
            q.f.extend([[o[1]], [o[2], u], [o[2], w], [-o[2], -u], [-o[2], -w]])
            continue
        h = q.merge([x for t in o for x in (t,t)], q.merge([u], [w], 2), 7)
        all_units.extend(h)
        if min(z, 7-z) < r:
            q.f.extend([[-h[6]], [-o[2], -u], [-o[2], -w]])
        if z == r:
            q.f.extend([[o[2]], [u], [-w], [h[6]]])
            if pat is not None:
                q.f.extend([[i] for i in sorted(chosen[pat])])
        support = []
        for s in (chosen if z == r else full):
            t = q.var()
            q.f.extend([[-t, i] for i in sorted(s)])
            support.append(t)
        q.f.append([-h[6]] + support)
    if r >= 0:
        q.atleast(all_units, 48)
    return q


@lru_cache(None)
def diagonal8():
    g = geometry(8)
    d = Counter(map(len, g.patterns(g.D)))
    assert d == {0: 1, 1: 16, 2: 66, 3: 28}
    patterns = [s for s in g.patterns(g.B) if len(s) == 8]
    reps = [s for s in patterns if sorted(s) <= sorted(g.flip(s, 'Mz'))]
    assert len(patterns) == 36 and len(reps) == 18
    assert set(patterns) == set(reps) | {g.flip(s, 'Mz') for s in reps}
    return reps


def by_xy(g, vs):
    groups = defaultdict(list)
    for i in vs:
        groups[g.rep[i][:2]].append(i)
    return list(groups.values())


def c08(b, pat=None, d=None, variant='col'):
    g = geometry(8)
    q = Formula(g)
    a = 24 - b//2
    reps = diagonal8()
    if pat is not None:
        assert b == 8
        q.f.extend([[i if i in reps[pat] else -i] for i in g.B])
    else:
        # Single Mz comparison, on a prefix. No additional anchor.
        prev = []
        for i in [i for i in g.A if g.rep[i][2] < 4][:12]:
            j, = g.flip([i], 'Mz')
            q.f.append(prev + [i, -j])
            u = q.var()
            q.f.extend([prev + [i,j,u], prev + [-i,-j,u]])
            prev = [-u]
    Y = []
    for group in by_xy(g, g.A):
        # Each orbit contributes one point on this vertical line.
        assert len(group) == 8
        if variant == 'wide':
            one, two = q.present(group), q.var()
            q.f.append([-two, one])
            for i in group:
                q.f.append([-two] + [j for j in group if j != i])
            Y.extend([one, two])
        else:
            Y.extend(q.count(group, 2))
    Z = [q.present(group) for group in by_xy(g, g.D)]
    assert len(Y) == 24 and len(Z) == 4
    if d is None:
        q.atleast(Y + q.count(Z, 3), a)
    else:
        assert 0 <= d <= 3
        q.atleast(Y, a-d)
        q.atleast(Z, d)
        q.atleast([-i for i in Z], 4-d)
        if d == 3:
            support = []
            for s in g.patterns(g.D):
                if len(s) == 3:
                    t = q.var()
                    q.f.extend([[-t, i] for i in sorted(s)])
                    support.append(t)
            q.f.append(support)
    if pat is None:
        q.atleast(g.B,b)
    return q


def c08_cases(group):
    if group == 'b8':
        return [(f'c08_b8_p{j:02}', c08(8, j).dimacs()) for j in range(len(diagonal8()))]
    if group in ['b2', 'b4', 'b6']:
        b = int(group[1])
        return [(f'c08_b{b}_d{d}', c08(b,d=d,variant='wide').dimacs()) for d in range(4)]
    raise ValueError(group)


@lru_cache(None)
def D_patterns(d):
    g = geometry(8)
    return [s for s in g.patterns(g.D) if len(s) == d]


@lru_cache(None)
def fixed(b,d,j,mode='wide'):
    g = geometry(8)
    q = c08(b, d=d, variant=mode)
    s = D_patterns(d)[j]
    q.f.extend([[i if i in s else -i] for i in g.D])
    return q
