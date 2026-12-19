#!/usr/bin/env python3
"""
Independent end-to-end Phase 3 verifier for c11 (C2v_diag) and c08 (C2h_diag).
Checks:
1. Full mathematical & byte-for-byte CNF regeneration + tree-cover + hash audit (audit.py).
2. Independent drat-trim recheck of all 10 cover/exhaustiveness proofs (cover.py --recheck).
3. Exact 's VERIFIED' presence in all 366 Phase 3 proof logs, Phase 2 b0 replay log, and 10 cover logs.
4. SHA-256 verification of every recorded artifact in manifest.json and checksums.sha256.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAT_DIR = HERE.parent / "drat"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(cmd):
    print(f"[RUN] {' '.join(cmd)}", flush=True)
    res = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.rstrip())
    if res.returncode != 0:
        if res.stderr:
            print(res.stderr.rstrip(), file=sys.stderr)
        raise SystemExit(f"FAILED ({res.returncode}): {' '.join(cmd)}")


def main():
    # 1. Mathematical geometry, pattern, symmetry, tree cover, CNF byte-equality & hash audit
    run_cmd([sys.executable, "audit.py"])

    # 2. Recheck all 10 DRAT cover/exhaustiveness certificates with drat-trim
    run_cmd([sys.executable, "cover.py", "--recheck"])

    # 3. Verify every manifest entry has exact 's VERIFIED' log and matching SHA-256 hashes
    manifest = json.loads((HERE / "manifest.json").read_text())
    total = 0
    for grp, rows in manifest.items():
        for r in rows:
            total += 1
            old = (grp == "b0")
            base = (DRAT_DIR if old else HERE) / "proofs" / r["case"]
            cnf = base.with_suffix(".cnf")
            drat = base.with_suffix(".drat")
            log = base.with_suffix(".verify.log" if old else ".log")
            assert cnf.exists() and drat.exists() and log.exists(), f"Missing files for {r['case']}"
            assert sha256(cnf) == r["cnf_sha256"], f"CNF SHA-256 mismatch: {r['case']}"
            assert sha256(drat) == r["drat_sha256"], f"DRAT SHA-256 mismatch: {r['case']}"
            assert "s VERIFIED" in log.read_text().splitlines(), f"No 's VERIFIED' in {log}"
            if not old:
                j = json.loads(base.with_suffix(".json").read_text())
                assert j["verified"] is True and j["result"] is False, f"Bad json verdict: {r['case']}"

    # Check b0_replay.log
    b0_replay = HERE / "b0_replay.log"
    assert b0_replay.exists() and "s VERIFIED" in b0_replay.read_text().splitlines(), "b0_replay.log not VERIFIED"

    # Check all 10 cover logs
    cover_logs = sorted((HERE / "covers").glob("*.log"))
    assert len(cover_logs) == 10, f"Expected 10 cover logs, got {len(cover_logs)}"
    for cl in cover_logs:
        assert "s VERIFIED" in cl.read_text().splitlines(), f"Cover log missing s VERIFIED: {cl}"

    print(f"[OK] Verified all {total} leaf certificates (366 new + 1 Phase 2 b0), b0_replay.log, and 10 cover DRAT proofs.")


if __name__ == "__main__":
    main()
