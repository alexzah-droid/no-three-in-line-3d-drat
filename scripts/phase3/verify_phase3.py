#!/usr/bin/env python3
"""
Independent end-to-end Phase 3 verifier for c11 (C2v_diag) and c08 (C2h_diag).
Checks:
1. Full mathematical & byte-for-byte CNF regeneration + tree-cover + hash audit (audit.py).
2. Independent drat-trim recheck of all cover/exhaustiveness proofs (cover.py --recheck).
3. Exact 's VERIFIED' presence in every manifest leaf log, the Phase 2 b0 replay log, and the\n   log of every cover proof that cover.py derives from the current split trees (count is dynamic:\n   10 for the published tree, 12 for a timeout-driven re-split such as c08 b6 with 120 leaves).
4. SHA-256 verification of every recorded artifact in manifest.json and checksums.sha256.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAT_DIR = Path(os.environ.get("N3L_DRAT_DIR", HERE.parent / "drat")).expanduser().resolve()
# Child processes run with cwd=scripts/phase3; pin overrides to absolute paths first.
if os.environ.get('N3L_DRAT_DIR'):
    os.environ['N3L_DRAT_DIR'] = str(Path(os.environ['N3L_DRAT_DIR']).expanduser().resolve())
if os.environ.get('N3L_DRAT_TRIM'):
    os.environ['N3L_DRAT_TRIM'] = str(Path(os.environ['N3L_DRAT_TRIM']).expanduser().resolve())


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
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        audited = Path(td) / "audited.json"
        run_cmd([sys.executable, "audit.py", "--manifest", str(audited)])
        regenerated = json.loads(audited.read_text())
    supplied = json.loads((HERE / "manifest.json").read_text())
    key = lambda rows: sorted((r["case"], r["cnf_sha256"], r["drat_sha256"]) for r in rows)
    assert set(regenerated) == set(supplied), "manifest groups differ from audit"
    for g in regenerated:
        assert key(regenerated[g]) == key(supplied[g]), f"manifest group {g} differs from audited leaf set"

    # 2. Recheck all DRAT cover/exhaustiveness certificates with drat-trim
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
    b0_meta = HERE / "b0_replay.json"
    assert b0_meta.exists(), "b0_replay.json missing (run prepare_b0.py)"
    bm = json.loads(b0_meta.read_text())
    (b0row,) = manifest["b0"]
    assert bm.get("case") == b0row["case"] and bm.get("check_rc") == 0 and bm.get("verified") is True, "bad b0_replay.json"
    assert bm.get("cnf_sha256") == b0row["cnf_sha256"] and bm.get("drat_sha256") == b0row["drat_sha256"], "b0 replay digests differ"

    # Every cover proof implied by the current trees must exist and be verified.
    expected = expected_covers()
    assert expected, "cover.py produced no cover formulas"
    for name, data in expected:
        base = HERE / "covers" / name
        cnf, log, meta = (base.with_suffix(e) for e in (".cnf", ".log", ".json"))
        assert cnf.exists() and log.exists() and meta.exists(), f"Missing cover artifacts: {name}"
        assert cnf.read_bytes() == data, f"Cover CNF differs from regenerated formula: {name}"
        assert "s VERIFIED" in log.read_text().splitlines(), f"Cover log missing s VERIFIED: {log}"
        j = json.loads(meta.read_text())
        assert j.get("verified") is True and j.get("result") is False, f"Bad cover verdict: {name}"
    names = {n for n, _ in expected}
    stale = sorted(p.stem for p in (HERE / "covers").glob("*.log") if p.stem not in names)
    if stale:
        print(f"[NOTE] ignoring {len(stale)} cover log(s) not implied by current trees: {', '.join(stale)}")

    # Checksum index written by report.py (required).
    idx = HERE / "checksums.sha256"
    assert idx.exists(), "checksums.sha256 missing (run report.py)"
    n = 0
    listed = set()
    for line in idx.read_text().splitlines():
        if not line.strip():
            continue
        sha, rel = line.split("  ", 1)
        f = (HERE / rel)
        if f.name.endswith(".json") and f.parent.name == "covers":
            pass
        assert f.exists() and sha256(f) == sha, f"checksum mismatch: {rel}"
        listed.add(f.resolve())
        n += 1
    # The index must cover every leaf CNF/DRAT/log and every expected cover artifact.
    required = set()
    for grp, rows in manifest.items():
        for r in rows:
            old = grp == "b0"
            base = (DRAT_DIR if old else HERE) / "proofs" / r["case"]
            required |= {base.with_suffix(".cnf"), base.with_suffix(".drat"),
                         base.with_suffix(".verify.log" if old else ".log")}
    required |= {HERE / "b0_replay.log", HERE / "b0_replay.json"}
    for name, _ in expected:
        base = HERE / "covers" / name
        required |= {base.with_suffix(e) for e in (".cnf", ".drat", ".log", ".json")}
    missing = sorted(str(p) for p in (q.resolve() for q in required) if p not in listed)
    assert not missing, f"checksums.sha256 does not cover {len(missing)} required file(s), e.g. {missing[:3]}"
    print(f"[OK] checksums.sha256: {n} files match")

    old = len(manifest.get("b0", []))
    print(f"[OK] Verified all {total} leaf certificates ({total - old} Phase 3 + {old} Phase 2 b0), "
          f"b0_replay.log, and {len(expected)} cover DRAT proofs.")


def expected_covers():
    """Names (with content tag) and DIMACS bytes of every cover formula, exactly as cover.py builds them."""
    sys.path.insert(0, str(HERE))
    import cover
    return [(name + "_" + hashlib.sha256(data).hexdigest()[:12], data)
            for name, data in [*cover.local_checks(), *cover.cube_checks()]]


if __name__ == "__main__":
    main()
