# Phase 3 DRAT Certification Report: `c11` (`C2v_diag`) & `c08` (`C2h_diag`)

> **NOTE (v1.0.0 scripts):** the `/workspace/no3inline-3d/...` paths below are archival locations from the original run. Use the repo-relative defaults (`scripts/drat/`, `scripts/phase3/`, `N3L_DRAT_DIR`) described in the root README.

**Result: BOTH STRATA 100% CLOSED AND INDEPENDENTLY VERIFIED UNSAT** for $a_3(8) le 94$ on ${0,dots,7}^3$ (OEIS A399138).

This brings the total number of completely closed, DRAT-certified symmetry strata from **5 to 7** (`c07`, `c08`, `c11`, `c12`, `c13`, `c15`, `c18`).

- **Solver:** PySAT 1.9.dev27 / CaDiCaL 1.9.5 (native binary DRAT)
- **Independent Checker:** `/workspace/no3inline-3d/drat/drat-trim` (`-i` binary mode, requiring exit code `0` and exact `s VERIFIED`)
- **Manifest (with SHA-256 of all CNFs & DRATs):** `/workspace/no3inline-3d/drat_phase3/manifest.json`
- **Full Checksum Index:** `/workspace/no3inline-3d/drat_phase3/checksums.sha256`
- **Per-leaf Log Stream:** `/workspace/no3inline-3d/drat_phase3/results.jsonl`
- **Astra 6.3 Design & Summary:** `/workspace/no3inline-3d/drat_phase3/astra_phase3_plan.md`

---

## Summary Table (All 367 Leaf Certificates)

| Stratum / Branch | Method / Partition | Verified CNFs | Sum Solve (s) | Max Solve (s) | Sum `drat-trim` (s) | Max `drat-trim` (s) | Binary DRAT Size | Status |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **`c11` (`C2v_diag`, all 9 branches)** | Dense 14-pt layer split ($r in {-1,0,1,2,3}$, $M_z, M_y$ symmetry, no anchors) | **23 / 23** | 153.30 | 16.61 | 185.94 | 20.85 | 256.31 MB (256,313,426 B) | **`s VERIFIED`** |
| **`c08` `b=0` (`a>=24`)** | Phase 2 direct proof (re-verified in `b0_replay.log`, 168.38s) | **1 / 1** | 59.46 | 59.46 | 103.40 | 103.40 | 89.38 MB (89,377,815 B) | **`s VERIFIED`** |
| **`c08` `b=2` (`a>=23`)** | Diagonal $x=y$ count $d in {0,1,2,3}$ (direct for $d=0,1$; 66+28 patterns for $d=2,3$) + 12-col compression + $M_z$ prefix lex | **96 / 96** | 117.85 | 7.66 | 112.89 | 10.56 | 200.75 MB (200,753,202 B) | **`s VERIFIED`** |
| **`c08` `b=4` (`a>=22`)** | Diagonal $x=y$ count $d in {0,1,2,3}$ (direct for $d=0$; 16+66+28 patterns for $d=1,2,3$) + 12-col compression + $M_z$ prefix lex | **111 / 111** | 516.99 | 19.70 | 538.07 | 21.32 | 886.63 MB (886,630,706 B) | **`s VERIFIED`** |
| **`c08` `b=6` (`a>=21`)** | All 111 $x=y$ patterns + 7 binary cube splits on $v=5$ (7 `.tree` files, 118 leaves total) + 12-col compression + $M_z$ prefix lex | **118 / 118** | 2,776.65 | 114.53 | 3,770.14 | 212.22 | 3,874.44 MB (3,874,436,923 B) | **`s VERIFIED`** |
| **`c08` `b=8` (`a>=20`)** | 36 legal anti-diagonal $x+y=7$ patterns reduced to 18 reps under $M_z$ + 12-col compression | **18 / 18** | 26.02 | 2.41 | 25.66 | 2.47 | 68.90 MB (68,898,125 B) | **`s VERIFIED`** |
| **Total (Phase 3 new + `b0`)** | **Both strata 100% closed** | **367 / 367** | **3,650.26** | **114.53** | **4,736.11** | **212.22** | **5.38 GB (5,376,410,197 B)** | **`s VERIFIED`** |

*Note: Solve and `drat-trim` sums are cumulative CPU/elapsed seconds across parallel workers; total wall-clock time for the entire Phase 3 run was ~28 minutes.*

---

## Independent Cover & Exhaustiveness DRAT Proofs (`covers/`)

Ten additional binary DRAT proofs (all independently rechecked with `drat-trim -i` returning exit code `0` and `s VERIFIED`) certify partition and pattern-list completeness:

| Cover Certificate | Purpose | DRAT Size (bytes) | Status |
|---|---|---:|---|
| `c11_dense_exhaustive` | Exhaustiveness of the 20 legal 14-point layer patterns in `c11` ($2a_z+b_z+d_z le 7$) | 3,410 | **`s VERIFIED`** |
| `c08_D_exhaustive` | Exhaustiveness of the $1+16+66+28 = 111$ legal $x=y$ patterns in `c08` ($d le 3$) | 4,894 | **`s VERIFIED`** |
| `c08_B8_exhaustive` | Exhaustiveness of the 36 legal $b=8$ anti-diagonal $x+y=7$ patterns in `c08` | 39,248 | **`s VERIFIED`** |
| `cover_c08_b6_d1_p00` .. `p05`, `p08` (7 proofs) | Tautological cube-cover UNSAT proof ($igwedge 
eg C_i$) for each of the 7 binary splits in `c08_b6` | 5 each | **`s VERIFIED`** |

---

## Reproduction & Verification

```bash
cd /workspace/no3inline-3d/drat_phase3
python3 verify_phase3.py
sha256sum --check --quiet checksums.sha256
```

For a full serial replay of every geometric DRAT certificate from scratch:
```bash
python3 audit.py --replay
```
