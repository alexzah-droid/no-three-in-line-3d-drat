#!/usr/bin/env python3
"""
Rock-solid Phase 2 runner: runs each case in its own child Python process with hard OS timeout
for solving (so Cadical195 C++ cleanly terminates on timeout) and separate drat-trim verification.
Strictly 5 concurrent worker slots.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import certify_strata as cs


def run_single_cli(stratum, case_id, solve_timeout, verify_timeout):
    coords, idx, lines = cs.build_grid(8)
    cases = cs.build_cases_for_stratum(stratum, coords, idx, lines)
    case = next(c for c in cases if c["case_id"] == case_id)

    cnf_path = os.path.join(cs.PROOFS_DIR, f"{case_id}.cnf")
    drat_path = os.path.join(cs.PROOFS_DIR, f"{case_id}.drat")
    log_path = os.path.join(cs.PROOFS_DIR, f"{case_id}.verify.log")
    nv = case["nv"]
    clauses = case["clauses"]
    nc = len(clauses)

    with open(cnf_path, "w") as f:
        f.write(f"p cnf {nv} {nc}\n")
        for cl in clauses:
            f.write(" ".join(map(str, cl)) + " 0\n")

    # Run solver in a child python subprocess with hard timeout
    solver_code = f"""
import json, shutil, time
import pysolvers
from pysat.solvers import Cadical195
clauses = []
with open({cnf_path!r}) as f:
    for ln in f:
        if ln.startswith(('p', 'c')) or not ln.strip(): continue
        clauses.append([int(x) for x in ln.split()[:-1]])
t0 = time.monotonic()
with Cadical195(with_proof=True) as s:
    s.append_formula(clauses)
    res = s.solve()
    dt = round(time.monotonic() - t0, 3)
    stats = s.accum_stats()
    out = {{"res": res, "solve_sec": dt, "conflicts": stats.get("conflicts", 0)}}
    if res is False:
        pysolvers.flushpr(s.prfp)
        s.prfile.seek(0)
        with open({drat_path!r}, "wb") as pf:
            shutil.copyfileobj(s.prfile, pf)
    elif res is True:
        out["model"] = s.get_model()
    print("RESULT_JSON:" + json.dumps(out))
"""
    t0 = time.monotonic()
    record = {
        "case_id": case_id,
        "stratum": stratum,
        "kud": case["kud"],
        "branch": case["branch"],
        "target_k": case["target_k"],
        "sym_break": case["sym_break"],
        "nv": nv,
        "nc": nc,
        "solve_sec": None,
        "conflicts": 0,
        "status": "TIMEOUT",
        "verify_sec": None,
        "verified": False,
        "drat_bytes": 0,
        "cnf_path": cnf_path,
        "drat_path": None,
        "cnf_sha256": cs.sha256_file(cnf_path),
        "drat_sha256": None,
    }

    try:
        pr = subprocess.run(
            [sys.executable, "-c", solver_code],
            capture_output=True, text=True, timeout=solve_timeout,
        )
        res_line = [ln for ln in pr.stdout.splitlines() if ln.startswith("RESULT_JSON:")]
        if not res_line:
            record["solve_sec"] = round(time.monotonic() - t0, 3)
            record["status"] = f"ERROR(rc={pr.returncode})"
            return record
        out = json.loads(res_line[-1][len("RESULT_JSON:"):])
        record["solve_sec"] = out["solve_sec"]
        record["conflicts"] = out["conflicts"]
        res = out["res"]
    except subprocess.TimeoutExpired:
        record["solve_sec"] = round(time.monotonic() - t0, 3)
        record["status"] = "TIMEOUT"
        if os.path.exists(drat_path):
            os.remove(drat_path)
        return record

    if res is False:
        record["status"] = "UNSAT"
        record["drat_path"] = drat_path
        record["drat_bytes"] = os.path.getsize(drat_path)
        record["drat_sha256"] = cs.sha256_file(drat_path)
        tv0 = time.monotonic()
        try:
            vr = subprocess.run(
                [cs.DRAT_TRIM, cnf_path, drat_path, "-i"],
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
        record["status"] = "SAT"
        num_orbs = case["num_orbs"]
        sol_pts = []
        for lit in out["model"]:
            if 1 <= lit <= num_orbs:
                for p in case["orbits"][lit - 1]:
                    sol_pts.append(coords[p])
        sol_pts = sorted(set(sol_pts))
        k_found = len(sol_pts)
        sol_path = os.path.join(cs.DRAT_DIR, f"best_a3_8_{k_found}.json")
        with open(sol_path, "w") as sf:
            json.dump({"m": 8, "size": k_found, "points": [list(p) for p in sol_pts]}, sf, indent=2)
        vr = subprocess.run([sys.executable, cs.VERIFY_3D, sol_path], capture_output=True, text=True)
        record["sat_k"] = k_found
        record["sat_path"] = sol_path
        record["sat_verify"] = vr.stdout.strip()
        record["verified"] = (vr.returncode == 0)

    return record


def run_slot(slot_name, queue):
    t_slot = time.monotonic()
    for stratum, case_id, stime, vtime in queue:
        rec = run_single_cli(stratum, case_id, stime, vtime)
        with open(cs.RESULTS_JSONL, "a") as out:
            out.write(json.dumps(rec) + "\n")
        mb = rec["drat_bytes"] / (1024 * 1024)
        print(
            f"[{slot_name} {time.monotonic()-t_slot:6.1f}s] {rec['case_id']:26s} "
            f"{rec['status']:8s} verified={str(rec['verified']):5s} "
            f"solve={rec['solve_sec']:6.2f}s verify={str(rec['verify_sec']):>6s}s "
            f"drat={mb:6.2f}MB conflicts={rec['conflicts']}",
            flush=True,
        )


def main():
    # 5 strictly independent worker slots (max 5 CPU cores total!)
    slots = {
        "W1": [("D2_axis",  "c09_D2_axis_tot_anc",  600, 360)],
        "W2": [("S4",       "c14_S4_tot_anc",       600, 360)],
        "W3": [("D2_diag",  "c10_D2_diag_tot_anc",  600, 360)],
        "W4": [
            ("C2v_diag", "c11_C2v_diag_b14_a17", 150, 240),
            ("C2v_diag", "c11_C2v_diag_b4_a22",  150, 240),
            ("C2v_diag", "c11_C2v_diag_b12_a18", 150, 240),
            ("C2v_diag", "c11_C2v_diag_b6_a21",  150, 240),
            ("C2v_diag", "c11_C2v_diag_b10_a19", 150, 240),
            ("C2v_diag", "c11_C2v_diag_b8_a20",  150, 240),
        ],
        "W5": [
            ("C2h_diag", "c08_C2h_diag_b8_a20",  200, 260),
            ("C2h_diag", "c08_C2h_diag_b2_a23",  200, 260),
            ("C2h_diag", "c08_C2h_diag_b6_a21",  200, 260),
            ("C2h_diag", "c08_C2h_diag_b4_a22",  200, 260),
        ],
    }

    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(run_slot, name, q) for name, q in slots.items()]
        for fut in as_completed(futs):
            fut.result()


if __name__ == "__main__":
    main()
