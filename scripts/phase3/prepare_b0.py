#!/usr/bin/env python3
"""Produce the Phase-2 c08 b0 leaf certificate that Phase 3 reuses, then replay it.

Writes <N3L_DRAT_DIR>/proofs/c08_C2h_diag_b0_a24.{cnf,drat,verify.log}, appends its record to
<N3L_DRAT_DIR>/results.jsonl, and writes scripts/phase3/b0_replay.{log,json}. An existing
verified record is reused, so the script is idempotent.
"""
import json
import subprocess
import sys
from pathlib import Path

import strata  # noqa: F401  (puts N3L_DRAT_DIR and scripts/ on sys.path)
import certify_strata as cs
import run_phase2 as rp2

HERE = Path(__file__).resolve().parent
CASE = "c08_C2h_diag_b0_a24"


def main(timeout=600):
    results = Path(cs.RESULTS_JSONL)
    rec = None
    if results.exists():
        for line in results.read_text().splitlines():
            r = json.loads(line)
            if r.get("case_id") == CASE and r.get("verified") and r.get("status") == "UNSAT":
                rec = r  # last matching record wins
    if rec is None or any(not Path(cs.PROOFS_DIR, CASE + e).exists() for e in (".cnf", ".drat"))             or not Path(cs.PROOFS_DIR, CASE + ".verify.log").exists():
        rec = rp2.run_single_cli("C2h_diag", CASE, timeout, timeout)
        if not (rec["verified"] and rec["status"] == "UNSAT"):
            sys.exit(f"b0 failed: {rec}")
        with results.open("a") as out:
            print(json.dumps(rec), file=out)
    cnf = Path(cs.PROOFS_DIR, CASE + ".cnf")
    drat = Path(cs.PROOFS_DIR, CASE + ".drat")
    if cs.sha256_file(str(cnf)) != rec["cnf_sha256"] or cs.sha256_file(str(drat)) != rec["drat_sha256"]:
        sys.exit("b0 canonical artifacts do not match results.jsonl digests")
    log = HERE / "b0_replay.log"
    with log.open("wb") as lf:
        pr = subprocess.run([cs.DRAT_TRIM, str(cnf), str(drat), "-i"],
                            stdout=lf, stderr=subprocess.STDOUT, timeout=timeout)
    ok = pr.returncode == 0 and "s VERIFIED" in log.read_text().splitlines()
    (HERE / "b0_replay.json").write_text(json.dumps({
        "case": CASE, "cnf_sha256": rec["cnf_sha256"], "drat_sha256": rec["drat_sha256"],
        "check_rc": pr.returncode, "verified": ok}, indent=2) + "\n")
    if not ok:
        sys.exit(f"b0 replay failed rc={pr.returncode}")
    print(f"b0 {CASE} UNSAT, replay s VERIFIED")


if __name__ == "__main__":
    main()
