"""Small independent DRAT checks of the local exhaustive covers and the signed cube trees.
These supplement, and never replace, checking the geometric leaf proofs with audit.py.
"""
import argparse
import json
import threading
import certify
import strata as st
from audit import leaves

HERE = st.HERE


def local(g, vs):
    q = st.Formula(g)
    q.f = [cl for cl in g.f if all(-i in vs for i in cl)]
    return q


def exclusion(vs, s):
    return [-i if i in s else i for i in vs]


def local_checks():
    # Projecting every c11 layer to z=0 preserves its two-dimensional geometry.
    g = st.geometry(11)
    A, B, D, full, _ = st.layers()[0]
    V = A+B+D
    q = local(g, V)
    # Duplicate literal weights through distinct, equivalent copies.
    W = V.copy()
    for i in A:
        copy = q.var()
        q.f.extend([[-copy,i], [copy,-i]])
        W.append(copy)
    q.atleast(W, 7)
    q.f.extend(exclusion(V, s) for s in full)
    yield 'c11_dense_exhaustive', q.dimacs()

    g = st.geometry(8)
    q = local(g, g.D)
    for d in range(4):
        q.f.extend(exclusion(g.D, s) for s in st.D_patterns(d))
    yield 'c08_D_exhaustive', q.dimacs()

    q = local(g, g.B)
    q.atleast(g.B,8)
    for s in st.diagonal8():
        for image in (s,g.flip(s,'Mz')):
            q.f.append(exclusion(g.B,image))
    yield 'c08_B8_exhaustive', q.dimacs()


def cube_checks():
    # The CNF consists solely of negated leaf paths. No geometry or count assumptions.
    for file in sorted((HERE/'proofs').glob('*.tree')):
        if file.stem.endswith(('L','R')):
            continue
        class Paths:
            def dimacs(self, path):
                return [-lit for lit in path]
        clauses = [cl for name, cl in leaves(file.stem, Paths(), ())]
        q = st.Formula(st.geometry(8))
        q.f = clauses
        yield 'cover_'+file.stem, q.dimacs()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--recheck', action='store_true')
    args = parser.parse_args()
    args.out = HERE/'covers'
    args.out.mkdir(exist_ok=True)
    args.conflicts = 1000000
    args.seconds = args.verify_seconds = 60
    args.mib = 512
    for name, data in [*local_checks(), *cube_checks()]:
        # Tree refinements change the conjunction. Bind the artifact name to its content.
        import hashlib
        tag = hashlib.sha256(data).hexdigest()[:12]
        r = certify.job(name+'_'+tag, data, args, threading.Semaphore(1))
        if not r['verified']:
            raise SystemExit(f'Unverified cover {name}')
        print(name, r['drat_bytes'], 'verified')


if __name__ == '__main__':
    main()
