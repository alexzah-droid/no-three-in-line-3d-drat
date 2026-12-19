"""Reconstruct the expected cover, check every formula and hash, optionally replay DRAT."""
import argparse
from collections import Counter
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
from functools import lru_cache

import strata as st
import certify as cert
from split import base

ROOT = st.HERE
if not __debug__:
    sys.exit('Run without -O so all audit assertions execute.')


@lru_cache(None)
def triples():
    # A collinear triple is uniquely determined by the two extremes and an interior point.
    P = list(itertools.product(range(8),repeat=3))
    assert P == st.pts
    result = []
    for i, j in itertools.combinations(range(512),2):
        a,b = P[i],P[j]
        dx,dy,dz = (t-s for s,t in zip(a,b))
        m = math.gcd(dx,dy,dz)
        for t in range(1,m):
            k = i + (j-i)*t//m
            assert P[k] == tuple(s + (u-s)*t//m for s,u in zip(a,b))
            result.append((i,k,j))
    return result


def independent_geometry(k):
    g=st.geometry(k)
    reps=[]
    for x,y,z in st.pts:
        w=7-z if k==8 else z
        S={(x,y,z),(7-x,7-y,w),(y,x,w),(7-y,7-x,z)}
        reps.append(min(S))
    ids={rep:i for i,rep in enumerate(sorted(set(reps)),1)}
    mapping=[ids[r] for r in reps]
    assert mapping==[i+1 for i in g.mp]
    for i,orb in enumerate(g.orbs,1):
        assert orb==[j for j,v in enumerate(mapping) if v==i]
    bad={frozenset(mapping[i] for i in T) for T in triples()}
    assert min(map(len,bad))==2
    minimal={s for s in bad if len(s)==2 or not any(frozenset(t) in bad for t in itertools.combinations(s,2))}
    assert len(minimal)==len(g.f)
    assert minimal=={frozenset(-x for x in cl) for cl in g.f}
    print(f'c{k:02} checked {len(triples())} triples and {len(minimal)} minimal clauses')
    return g


def subsets(g, vs):
    """Second implementation, by extending all allowed prefixes with bit masks."""
    order=list(vs)
    pos={x:j for j,x in enumerate(order)}
    no=[[] for _ in vs]
    for cl in g.f:
        if all(-lit in pos for lit in cl):
            J=sorted(pos[-lit] for lit in cl)
            no[J[-1]].append(sum(1<<j for j in J[:-1]))
    ok=[0]
    for j in range(len(order)):
        ok += [m|(1<<j) for m in ok if all(m&bad!=bad for bad in no[j])]
    return {frozenset(v for j,v in enumerate(order) if m>>j & 1) for m in ok}


def check_layers():
    g=independent_geometry(11)
    assert list(st.c11_cases())==[('c11_flat',(-1,None))]+[
        (f'c11_r{r}_p{j:02}',(r,j)) for r in (0,1) for j in range(10)
    ]+[('c11_r2',(2,None)),('c11_r3',(3,None))]
    for z,(A,B,D,full,chosen) in enumerate(st.layers()):
        V=A+B+D
        ok=subsets(g,V)
        assert ok==set(g.patterns(V))
        counts=Counter()
        for S in ok:
            a,b,d=[len(S.intersection(U)) for U in (A,B,D)]
            w=2*a+b+d
            counts[w]+=1
            assert w<=7 and a<=3 and b<=1 and d<=1
            if w==6:
                assert (a,b,d) in [(3,0,0),(2,1,1)]
            if w==7:
                r=min(z,7-z)
                s=g.flip(S,'Mz') if z>=4 else S
                if s not in st.layers()[r][4]:
                    s=g.flip(s,'My')
                assert s in st.layers()[r][4]
        assert counts[7]==20 and counts[6]==148
    # If no layer contributes seven, all must contribute six to reach 48.
    assert 5+7*6 < 48
    print('c11 checked all layer patterns, both reflections and 23 cases')


def check_diag():
    g=independent_geometry(8)
    for group in st.by_xy(g,g.A)+st.by_xy(g,g.B)+st.by_xy(g,g.D):
        x,y,_=g.rep[group[0]]
        for i in group:
            assert sum(st.pts[j][:2]==(x,y) for j in g.orbs[i-1])==(2 if x==y else 1)
    D=subsets(g,g.D)
    assert Counter(map(len,D))=={0:1,1:16,2:66,3:28}
    for d in range(4):
        assert set(st.D_patterns(d))=={s for s in D if len(s)==d}
        assert all(g.flip(s,'Mz')==s for s in st.D_patterns(d))
    B=subsets(g,g.B)
    assert max(map(len,B))==8
    reps=st.diagonal8()
    assert len(reps)==18 and set(reps)|{g.flip(s,'Mz') for s in reps}=={s for s in B if len(s)==8}
    for b in range(9):
        for a in range(113):
            if 2*a+b>=48:
                assert a>=24-b//2 and b>=2*(b//2)
    print('c08 checked projection caps, diagonal patterns, Mz and trimming')


def branch_cases(b):
    if b==0:
        name='c08_C2h_diag_b0_a24'
        cases=st.cs.build_cases_for_stratum('C2h_diag',st.pts,st.idx,st.lines)
        c=next(c for c in cases if c['case_id']==name)
        q=st.Formula(st.geometry(8))
        q.f,q.n=c['clauses'],c['nv']
        yield name,q.dimacs()
    elif b==8:
        yield from st.c08_cases('b8')
    else:
        for d in range(4):
            if (b,d) in [(2,0),(2,1),(4,0)]:
                yield f'c08_b{b}_d{d}',st.c08(b,d=d,variant='wide').dimacs()
            else:
                for j in range(len(st.D_patterns(d))):
                    name=base(b,d,j)
                    q=st.fixed(b,d,j)
                    yield from leaves(name,q,())


def leaves(name,q,path):
    tree=ROOT/'proofs'/(name+'.tree')
    if not tree.exists():
        yield name,q.dimacs(path)
        return
    record=json.loads(tree.read_text())
    v=record['var']
    assert tuple(record['path'])==path
    g=st.geometry(8)
    assert type(v) is int and v in g.A+g.B and v not in set(map(abs,path))
    yield from leaves(name+'L',q,path+(v,))
    yield from leaves(name+'R',q,path+(-v,))


def verify(name,data,replay):
    old=name=='c08_C2h_diag_b0_a24'
    basepath=(st.DRAT_DIR if old else ROOT)/'proofs'/name
    cnf,proof=[basepath.with_suffix(ext) for ext in ('.cnf','.drat')]
    log=basepath.with_suffix('.verify.log' if old else '.log')
    assert data==cnf.read_bytes(), name
    if old:
        records=[json.loads(line) for line in (st.DRAT_DIR/'results.jsonl').read_text().splitlines()]
        matches=[r for r in records if r['case_id']==name and r['verified'] and r['status']=='UNSAT']
        assert matches, name
        rec=matches[-1]
        rec=dict(rec,case=name,solve_s=rec['solve_sec'],verify_s=rec['verify_sec'])
        if (ROOT/'b0_replay.json').exists():
            rechecked=json.loads((ROOT/'b0_replay.json').read_text())
            assert rechecked['check_rc']==0 and rechecked['verified']
            assert all(rechecked[key]==rec[key] for key in ('cnf_sha256','drat_sha256'))
            assert 's VERIFIED' in (ROOT/'b0_replay.log').read_text().splitlines()
    else:
        rec=json.loads(basepath.with_suffix('.json').read_text())
        assert rec['result'] is False and rec['verified'] and rec['check_rc']==0 and rec['case']==name, name
    assert 's VERIFIED' in log.read_text().splitlines(), name
    assert cert.digest(cnf)==rec['cnf_sha256'] and cert.digest(proof)==rec['drat_sha256'], name
    assert rec['drat_bytes']==proof.stat().st_size
    if replay:
        check=subprocess.run([cert.TRIM,cnf,proof,'-i'],capture_output=True,timeout=900)
        assert check.returncode==0 and b's VERIFIED' in check.stdout.splitlines(),name
    return {key:rec[key] for key in ['case','cnf_sha256','drat_sha256','drat_bytes','solve_s','verify_s']}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('groups',nargs='*',default=['c11','b0','b2','b4','b6','b8'])
    parser.add_argument('--replay',action='store_true',help='re-run drat-trim on every proof in the requested groups')
    parser.add_argument('--manifest',type=Path)
    args=parser.parse_args()
    if 'c11' in args.groups:
        check_layers()
    if any(group!='c11' for group in args.groups):
        check_diag()
    records={}
    for group in args.groups:
        assert group in ['c11','b0','b2','b4','b6','b8']
        if group=='c11':
            cases=((name,st.c11(*key).dimacs()) for name,key in st.c11_cases())
        else:
            cases=branch_cases(int(group[1:]))
        items=[verify(name,data,args.replay) for name,data in cases]
        assert items and len(set(i['case'] for i in items))==len(items)
        records[group]=items
        print(group, len(items), 'verified', *(round(sum(i[key] for i in items),3) for key in ('solve_s','verify_s','drat_bytes')),flush=True)
    if args.manifest:
        args.manifest.write_text(json.dumps(records,indent=2)+'\n')


if __name__=='__main__':
    main()
