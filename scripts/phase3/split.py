"""Run exact D patterns, then recursively split any unfinished leaves."""
import argparse
import concurrent.futures as cf
import json
import threading
from collections import Counter
import time
from pathlib import Path
import strata as st
import certify as cert
from pysat.solvers import Cadical195


def pick(q, path):
    g=st.geometry(8)
    # Positive geometry is represented by orbit IDs. Count short residual constraints.
    with Cadical195(bootstrap_with=q.f) as s:
        ok, trail=s.propagate(assumptions=list(path))
        known=set(trail) | set(path)
        avail=set(g.A+g.B)-{abs(i) for i in known}
        if not ok or not avail:
            raise RuntimeError('retry leaf directly')
        degree=Counter()
        for cl in g.f:
            if any(i in known for i in cl):
                continue
            left=[-i for i in cl if -i in avail]
            for v in left:
                degree[v]+=8 if len(left)==2 else 1
        scores=[]
        for v in sorted(avail, key=lambda x:(-degree[x],x))[:16]:
            values=[]
            for lit in (v,-v):
                valid, more=s.propagate(assumptions=list(path)+[lit])
                values.append(1+len(set(more)-known) if valid else 500)
            a,b=values
            scores.append((a*b+2*(a+b),degree[v],-v))
        return -max(scores)[2]


def base(b,d,j):
    return f'c08_b{b}_d{d}_p{j:02}'


def run(args):
    g=st.geometry(8)
    todo=[]
    for spec in args.tasks:
        b,d=map(int,spec)
        for j,s in enumerate(st.D_patterns(d)):
            impact=sum(bool(s.intersection(-i for i in cl)) for cl in g.f)
            todo.append((b,d,j,impact))
    slots=threading.Semaphore(args.checkers)
    todo.sort(key=lambda t:(t[0],t[3],t[1],t[2]))

    t=time.monotonic()
    def process(b,d,j,name,path):
        q=st.fixed(b,d,j)
        tree=args.out/(name+'.tree')
        if tree.exists():
            return json.loads(tree.read_text())['var']
        r=cert.job(name,q.dimacs(path),args,slots)
        print(round(time.monotonic()-t,1),name,r['result'],r['verified'],r.get('solve_s'),
              r.get('verify_s'),r.get('drat_bytes'),flush=True)
        if r['verified']:
            return None
        if r['result'] is not None or len(path)>=args.depth:
            return False
        v=pick(q,path)
        tree.write_text(json.dumps(dict(var=v,path=path)))
        return v
    failed=[]
    with cf.ThreadPoolExecutor(args.workers) as pool:
        futures={}
        def add(b,d,j,n,path):
            futures[pool.submit(process,b,d,j,n,path)]=(b,d,j,n,path)
        for b,d,j,_ in todo:
            add(b,d,j,base(b,d,j),())
        while futures:
            done,_=cf.wait(futures,return_when=cf.FIRST_COMPLETED)
            for future in done:
                b,d,j,n,path=futures.pop(future)
                v=future.result()
                if v is False:
                    failed.append(n)
                elif v is not None:
                    for side,lit in [('L',v),('R',-v)]:
                        add(b,d,j,n+side,path+(lit,))
    if failed:
        raise SystemExit(f'Unresolved {failed}')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('tasks',nargs='+',choices=[str(b)+str(d) for b in [2,4,6] for d in range(4)])
    ap.add_argument('--out',type=Path,default=st.HERE/'proofs')
    ap.add_argument('--workers',type=int,default=6)
    ap.add_argument('--checkers',type=int,default=3)
    ap.add_argument('--mib',type=int,default=1500)
    ap.add_argument('--seconds',type=int,default=95)
    ap.add_argument('--conflicts',type=int,default=3000000)
    ap.add_argument('--verify-seconds',type=int,default=360)
    ap.add_argument('--depth',type=int,default=16)
    ap.add_argument('--recheck',action='store_true')
    args=ap.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    run(args)
