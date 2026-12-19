#!/usr/bin/env python3
"""Resume only the selected proof strategy. Phase 2's c08 b0 certificate is an input."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
import threading
import certify
import split
import strata as st
from pathlib import Path
import os
# Child processes run with cwd=scripts/phase3; pin overrides to absolute paths first.
if os.environ.get('N3L_DRAT_DIR'):
    os.environ['N3L_DRAT_DIR'] = str(Path(os.environ['N3L_DRAT_DIR']).expanduser().resolve())
if os.environ.get('N3L_DRAT_TRIM'):
    os.environ['N3L_DRAT_TRIM'] = str(Path(os.environ['N3L_DRAT_TRIM']).expanduser().resolve())


def batch(args, items):
    checkers = threading.Semaphore(args.checkers)
    with ThreadPoolExecutor(args.workers) as pool:
        futures = [pool.submit(certify.job, name, data, args, checkers) for name, data in items]
        for future in futures:
            result = future.result()
            if not result['verified']:
                raise RuntimeError(f"Unverified case {result['case']}. See its JSON record.")


def seed_splits(out):
    for j in (0, 1, 2, 3, 4, 5, 8):
        name = split.base(6,1,j)
        tree = out / (name + '.tree')
        if not tree.exists() and not (out / (name + '.drat')).exists():
            tree.write_text(json.dumps(dict(var=5, path=[])))


def execute(*command):
    subprocess.run([sys.executable, *command], cwd=st.HERE, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=7)
    parser.add_argument('--checkers', type=int, default=3)
    parser.add_argument('--mib', type=int, default=1500)
    parser.add_argument('--seconds', type=int, default=120)
    parser.add_argument('--verify-seconds', type=int, default=480)
    parser.add_argument('--through', choices=['c11','b8','b2','b4','b6'], default='b6')
    args = parser.parse_args()
    args.out = st.HERE / 'proofs'
    args.out.mkdir(exist_ok=True)
    args.recheck = False
    args.depth = 32
    args.conflicts = 3200000
    batch(args, [(name,st.c11(*key).dimacs()) for name,key in st.c11_cases()])
    execute('audit.py', 'c11')
    if args.through=='c11':
        return
    batch(args, st.c08_cases('b8'))
    execute('audit.py','b0','b8')
    if args.through=='b8':
        return
    for b in (2,4,6):
        direct = {2:[0,1],4:[0],6:[]}[b]
        batch(args, [(f'c08_b{b}_d{d}', st.c08(b, d=d, variant='wide').dimacs()) for d in direct])
        if b==6:
            seed_splits(args.out)
        args.tasks = [str(b)+str(d) for d in range(4) if d not in direct]
        split.run(args)
        execute('audit.py',f'b{b}')
        if args.through==f'b{b}':
            break
    if args.through=='b6':
        # Generate and drat-trim-verify the cover/exhaustiveness proofs first,
        # then independently re-run drat-trim on all of them.
        execute('cover.py')
        execute('cover.py','--recheck')
        execute('audit.py','--manifest','manifest.json')
        execute('report.py')


if __name__=='__main__':
    main()
