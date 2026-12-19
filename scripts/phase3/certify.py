"""One solver/checker per job. Each proof is over an ordinary DIMACS including any units."""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
DRAT_DIR = Path(os.environ.get('N3L_DRAT_DIR', HERE.parent / 'drat')).expanduser().resolve()
TRIM = Path(os.environ.get('N3L_DRAT_TRIM') or (DRAT_DIR / 'drat-trim')).expanduser().resolve()


def solver(cnf, proof, limit):
    import pysolvers
    from pysat.solvers import Cadical195
    from pysat.formula import CNF
    with Cadical195(with_proof=True) as s:
        s.append_formula(CNF(from_file=cnf).clauses)
        s.conf_budget(int(limit))
        result = s.solve_limited()
        if result is False:
            pysolvers.flushpr(s.prfp)
            s.prfile.seek(0)
            with open(proof, 'wb') as out:
                shutil.copyfileobj(s.prfile, out)
        print(json.dumps(dict(result=result, stats=s.accum_stats(),
                              model=s.get_model() if result else None)))


def checker(cnf, proof, log, mib):
    size = int(mib)*1024**2
    resource.setrlimit(resource.RLIMIT_AS, (size, size))
    with open(log, 'wb') as out:
        os.dup2(out.fileno(), 1)
        os.dup2(out.fileno(), 2)
        os.execv(TRIM, [str(TRIM), cnf, proof, '-i'])


def digest(f):
    with open(f,'rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()


def job(name, data, args, slots):
    base = args.out / name
    cnf, proof, log, meta = [base.with_suffix(ext) for ext in ('.cnf','.drat','.log','.json')]
    if cnf.exists() and cnf.read_bytes() != data:
        raise ValueError(f'CNF mismatch for {name}')
    if not cnf.exists():
        if getattr(args, 'recheck', False):
            raise ValueError(f'missing CNF for recheck: {name}')
        cnf.write_bytes(data)
    rec = dict(case=name, cnf_sha256=digest(cnf))
    if proof.exists() and meta.exists():
        prev = json.loads(meta.read_text())
        if prev['cnf_sha256'] != rec['cnf_sha256'] or prev.get('drat_sha256') != digest(proof):
            raise ValueError(f'hash mismatch for {name}')
        rec = prev
        if not args.recheck and rec.get('verified') and log.exists() and 's VERIFIED' in log.read_text().splitlines():
            return rec
    else:
        if args.recheck:
            raise ValueError(f'missing proof or metadata for {name}')
        t = time.monotonic()
        tmp = str(proof)+'.tmp'
        try:
            p = subprocess.run([sys.executable, __file__, '_solve', cnf, tmp, str(args.conflicts)],
                               timeout=args.seconds, capture_output=True, check=True)
            out = json.loads(p.stdout)
        except subprocess.TimeoutExpired:
            out = dict(result=None)
        rec.update(out, solve_s=round(time.monotonic()-t,3), verified=False)
        if out['result'] is not False:
            Path(tmp).unlink(missing_ok=True)
            meta.write_text(json.dumps(rec,indent=2))
            return rec
        os.replace(tmp,proof)
        rec.update(drat_sha256=digest(proof), drat_bytes=proof.stat().st_size)
        meta.write_text(json.dumps(rec,indent=2))
    with slots:
        t = time.monotonic()
        # Rechecks write to a temporary log so cover checksums stay stable after report.py.
        check_log = log if not args.recheck else Path(str(log)+'.recheck')
        try:
            p = subprocess.run([sys.executable, __file__, '_check', cnf, proof, check_log, str(args.mib)],
                               timeout=args.verify_seconds)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            rc = 'timeout'
        status = rc == 0 and check_log.exists() and 's VERIFIED' in check_log.read_text().splitlines()
        if args.recheck:
            check_log.unlink(missing_ok=True)
            if not status:
                raise ValueError(f'recheck failed for {name}: rc={rc}')
            return rec
        rec.update(check_rc=rc,verified=status,verify_s=round(time.monotonic()-t,3))
        meta.write_text(json.dumps(rec,indent=2))
    return rec


def main():
    import strata as st
    ap = argparse.ArgumentParser()
    ap.add_argument('group')
    ap.add_argument('--out',type=Path,default=HERE/'proofs')
    ap.add_argument('--workers',type=int,default=6)
    ap.add_argument('--checkers',type=int,default=3)
    ap.add_argument('--mib',type=int,default=1400)
    ap.add_argument('--seconds',type=int,default=100)
    ap.add_argument('--conflicts',type=int,default=2400000)
    ap.add_argument('--verify-seconds',type=int,default=360)
    ap.add_argument('--recheck',action='store_true')
    args=ap.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    if args.group == 'c11':
        cases = [(name,st.c11(*key).dimacs()) for name,key in st.c11_cases()]
    else:
        cases = st.c08_cases(args.group)
    slots=threading.Semaphore(args.checkers)
    with cf.ThreadPoolExecutor(args.workers) as pool:
        fs = [pool.submit(job,name,data,args,slots) for name,data in cases]
        verified=0
        for future in cf.as_completed(fs):
            r=future.result()
            verified+=int(r['verified'])
            print(r['case'], r['result'], r['verified'], r.get('solve_s'),r.get('verify_s'),
                  r.get('stats',{}).get('conflicts'),r.get('drat_bytes'),flush=True)
    print(f'{verified}/{len(cases)} verified')
    if not verified or verified!=len(cases):
        sys.exit(1)


if __name__ == '__main__':
    if sys.argv[1:2]==['_solve']:
        solver(*sys.argv[2:])
    elif sys.argv[1:2]==['_check']:
        checker(*sys.argv[2:])
    else:
        main()
