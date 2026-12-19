# DRAT Certificates & Verification Manifest

This directory contains the complete verification ledger for our 3D no-three-in-line ($[8]^3$, $a_3(8)$, OEIS `A399138`) symmetry-stratum certification campaign:

- `manifest.json` — machine-readable SHA-256 manifest of all 57 CNF instances run, including the 46 `UNSAT` cases independently verified (`s VERIFIED`) by `marijnheule/drat-trim` (commit `2e3b2dc0ecf938addbd779d42877b6ed69d9a985`), with exact solve times, verification times, variable/clause counts, and binary DRAT proof SHA-256 hashes.
- `results.jsonl` — line-delimited run log for all 57 cases.
- `verified_cnfs_and_logs.tar.gz` — compact archive (~1.9 MB) containing all **46 verified DIMACS `.cnf` files** and their corresponding **46 `drat-trim` verification logs** (`s VERIFIED`).

## Why binary `.drat` files are excluded from Git

The 46 binary `.drat` proof files total **752.81 MB** (535.55 MB for the 5 completely closed strata + 217.26 MB for the 6 verified weight branches on `C2v_diag` and `C2h_diag`), which exceeds Git's practical repository size limits. Every proof's exact byte size and SHA-256 digest is recorded in `manifest.json`.

## Regenerating and independently checking the DRAT proofs

1. Build `marijnheule/drat-trim` at commit `2e3b2dc0ecf9` with `gcc -O3`.
2. Install Python 3 with `python-sat` (`PySAT 1.9.dev27` / CaDiCaL 1.9.5).
3. Run `scripts/certify_strata.py` and `scripts/run_phase2.py` (or solve any extracted `.cnf` from `verified_cnfs_and_logs.tar.gz` directly with CaDiCaL 1.9.5 emitting binary DRAT) and verify with:

```bash
drat-trim <case>.cnf <case>.drat -i
```

A valid verification exits with status `0` and prints `s VERIFIED`.
