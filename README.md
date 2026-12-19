# DRAT-Certified Symmetry-Stratum Bounds for the 3D No-Three-In-Line Problem on $[8]^3$

**[Русская версия (README.ru.md)](README.ru.md)** | **[Preliminary Technical Note (docs/preliminary-note.md)](docs/preliminary-note.md)**

Machine-checked `UNSAT` certificates (CaDiCaL 1.9.5 + `marijnheule/drat-trim` `2e3b2dc0ecf9`) and a near-symmetric Rust search campaign (`search46p3`) for the 3D no-three-in-line problem on the cube grid $\{0,\dots,7\}^3$ ($m = 8$, $a_3(8)$, OEIS [`A399138`](https://oeis.org/A399138)), directly addressing the open symmetry strata reported by Kudriashov (`arXiv:2609.25133`, §3.4).

---

## Main Certified Theorem

> **Theorem (DRAT-Certified Upper Bounds on 5 Complete Symmetry Strata).**  
> For every subgroup $H \le O_h$ conjugate to **`C2v_axis` (`c13`)**, **`C4` (`c15`)**, **`C2v_mixed` (`c12`)**, **`C2h_axis` (`c07`)**, or **`C3v` (`c18`)**, every $H$-invariant admissible (no-three-in-line) subset $S \subset \{0,\dots,7\}^3$ satisfies
> $$|S| \le 94.$$

All five strata remained open (`FEASIBLE` after ~2,400 s CP-SAT) in Kudriashov (`arXiv:2609.25133`). In total, **46 / 57** CNF instances are proved `UNSAT` and independently verified (`s VERIFIED`) by `drat-trim` (**752.81 MB** of binary DRAT proofs, **0** `SAT`, **0** verification failures): **40 / 40** CNFs (535.55 MB) close the 5 complete strata above, and **6** additional CNFs (217.26 MB) close weight branches on `C2v_diag` and `C2h_diag`.

### Summary of All 9 Order-4 $O_h$ Classes ($K \ge 96$) + $C_{3v}$ ($K \ge 95$)

| Kud. | Stratum | Generators | Orbits $(n_1,n_2,n_4)$ / $(n_1,n_3,n_6)$ | Target $K$ | Status | Verified CNFs | Solve (s) | Verify (s) | DRAT (MB) |
|---|---|---|---|---:|---|---:|---:|---:|---:|
| `c13` | **`C2v_axis`** | $M_x, M_y$ | $(0, 0, 128)$ | $\ge 96$ | **UNSAT (CLOSED)** | **1 / 1** | 0.14 | 0.18 | 0.27 |
| `c15` | **`C4`** | $Q$ | $(0, 0, 128)$ | $\ge 96$ | **UNSAT (CLOSED)** | **17 / 17** | 67.50 | 73.90 | 144.80 |
| `c12` | **`C2v_mixed`** | $s, M_z$ | $(0, 32, 112)$ | $\ge 96$ | **UNSAT (CLOSED)** | **5 / 5** | 94.93 | 135.49 | 113.28 |
| `c07` | **`C2h_axis`** | $R_z, I$ | $(0, 0, 128)$ | $\ge 96$ | **UNSAT (CLOSED)** | **1 / 1** | 96.53 | 156.48 | 93.42 |
| `c18` | **`C3v`** | $P, s$ | $(8, 56, 56)$ | $\ge 95$ | **UNSAT (CLOSED)** | **16 / 16** | 146.48 | 224.43 | 183.78 |
| `c11` | `C2v_diag` | $s, R_z$ | $(0, 64, 96)$ | $\ge 96$ | **PARTIAL** ($b=0,2,4,6,16$) | **5 / 9** | 707.65 | 168.26 | 132.02 |
| `c08` | `C2h_diag` | $d, I$ | $(0, 32, 112)$ | $\ge 96$ | **PARTIAL** ($b=0$) | **1 / 5** | 860.08 | 103.40 | 85.24 |
| `c09` | `D2_axis` | $R_z, R_x$ | $(0, 0, 128)$ | $\ge 96$ | TIMEOUT (600 s) | 0 / 1 | 600.20 | — | — |
| `c10` | `D2_diag` | $R_z, d$ | $(0, 0, 128)$ | $\ge 96$ | TIMEOUT (600 s) | 0 / 1 | 600.21 | — | — |
| `c14` | `S4` | $U$ | $(0, 0, 128)$ | $\ge 96$ | TIMEOUT (600 s) | 0 / 1 | 600.23 | — | — |

### Phase 3 update (19 Dec 2026): `c11` and `c08` fully closed — 7 complete strata

Cube-and-conquer splits (dense-layer / diagonal-pattern partitions + residual symmetry breaking) close the two remaining partial order-4 strata. **7 symmetry strata are now completely DRAT-certified:** `c07`, `c08`, `c11`, `c12`, `c13`, `c15`, `c18` (every $H$-invariant admissible set has $|S| \le 94$).

| Stratum | Verified leaf CNFs | Sum solve (s) | Sum `drat-trim` (s) | Binary DRAT |
|---|---:|---:|---:|---:|
| `c11` (`C2v_diag`, all 9 branches) | **23 / 23** | 153.30 | 185.94 | 256.31 MB |
| `c08` (`C2h_diag`, $b=0,2,4,6,8$) | **344 / 344** | 3,496.96 | 4,550.17 | 5,120.10 MB |
| **Total** | **367 / 367** | **3,650.26** | **4,736.11** | **5.38 GB** |

Plus **cover/exhaustiveness DRAT proofs** (10 for the published split trees; the count is dynamic and rises if timeout-driven re-splitting produces more trees) (pattern-list completeness and cube covers), all `s VERIFIED`. The 5.38 GB of binary DRAT is archived externally (not in Git); SHA-256 of every CNF and DRAT is in [`certificates/phase3/`](certificates/phase3/). Scripts: [`scripts/phase3/`](scripts/phase3/); full report: [`reports/report_c11_c08_drat.md`](reports/report_c11_c08_drat.md). Remaining open: `D2_axis` (`c09`), `D2_diag` (`c10`), `S4` (`c14`).


---

## Near-Symmetric Search (`search46p3`)

In parallel, we ran a 20-minute 3-core Rust campaign (`search46p3/`, 1,220 s wall time, ~3,660 CPU-s) searching for asymmetric completions of 46-pair + 3-unmatched and 45-pair + 5-unmatched cores across all 5 $O_h$ involutions (`C2_diag`, `C2_z`, `Ci`, `Cs_diag`, `Cs_axis`), strictly excluding all **48** $O_h$ images of the three known $K=94$ basins:

- **134,198** restarts, **284,430** valid paired cores (**157,283** distinct: 29,276 92-cores + 128,007 90-cores), **1,660,808** exact drop-one-pair 90-probes, and **212,220** two-pair hits.
- **No $K \ge 95$ configuration found.** Best non-excluded configuration reached **$K = 94$** (`C2_diag`, both `46+2` and `45+4`).

---

## Repository Structure

```text
.
├── README.md                              # English overview
├── README.ru.md                           # Russian overview (Русская версия)
├── LICENSE                                # MIT License
├── docs/
│   └── preliminary-note.md                # Simplified preliminary technical note
├── scripts/
│   ├── certify_strata.py                  # Orbit-CNF generator & DRAT certification pipeline
│   ├── run_phase2.py                      # Phase 2 weight-branch & normalizer-anchor runner
│   ├── verify_3d.py                       # Zero-dependency exact 3D witness verifier
│   └── orbit_cadical_blitz.py             # Orbit-CNF CaDiCaL exploration script
├── search46p3/
│   ├── Cargo.toml                         # Zero-dependency Rust crate
│   └── src/main.rs                        # 46-pairs+3 / 45-pairs+5 exact completion engine
├── witnesses/
│   ├── best_a3_7.json                     # Verified m=7, |S|=74 witness
│   ├── best_a3_8.json                     # Verified m=8, |S|=94 witness (basin 1)
│   └── best_a3_8_basin2.json              # Verified m=8, |S|=94 witness (basin 2)
├── certificates/
│   ├── README.md                          # Notes on the 752.81 MB binary DRAT proofs
│   ├── manifest.json                      # Full SHA-256 manifest of all 57 cases
│   ├── results.jsonl                      # Line-delimited run log
│   └── verified_cnfs_and_logs.tar.gz      # All 46 verified .cnf + drat-trim .verify.log files
└── reports/
    ├── report_order4_drat.md              # Full DRAT certification report
    ├── report_46p3.md                     # Full search46p3 campaign report
    ├── astra_drat_plan.md                 # Encoding & symmetry-breaking plan
    └── astra_46p3_design.md               # search46p3 architecture design
```

---

## Quick Verification & Reproduction

### 1. Independently verify the 3D witnesses (zero dependencies)

```bash
python3 scripts/verify_3d.py \
  witnesses/best_a3_7.json \
  witnesses/best_a3_8.json \
  witnesses/best_a3_8_basin2.json
```

Expected output:
- `witnesses/best_a3_7.json`: `m=7, |S|=74, checked=64824 triples, 0 collinear`
- `witnesses/best_a3_8.json`: `m=8, |S|=94, checked=134044 triples, 0 collinear`
- `witnesses/best_a3_8_basin2.json`: `m=8, |S|=94, checked=134044 triples, 0 collinear`

### 2. Inspect the 46 verified CNFs and `drat-trim` logs

```bash
tar -xzf certificates/verified_cnfs_and_logs.tar.gz -C /tmp/
grep -c "s VERIFIED" /tmp/drat_verified/*.verify.log
```

### 3. Build and self-test `search46p3`

```bash
cd search46p3
RUSTFLAGS="-C target-cpu=native -C lto=fat" cargo build --release
./target/release/search46p3 --test
```

### 4. Re-run DRAT certification from scratch

Requires Python 3.11+, `python-sat` (`PySAT 1.9.dev27` / CaDiCaL 1.9.5), and `marijnheule/drat-trim` (commit `2e3b2dc0ecf9`, compiled with `gcc -O3`).

Artifacts default to `scripts/drat/` (Phase 2) and `scripts/phase3/` (Phase 3), with drat-trim at `scripts/drat/drat-trim`; override with `N3L_DRAT_DIR` / `N3L_DRAT_TRIM`.

```bash
# Closed Phase-2 strata c07, c12, c13, c15, c18 (40 CNFs):
python3 scripts/certify_strata.py --strata C2h_axis C2v_mixed C2v_axis C4 C3v --workers 5
# Exploratory Phase-2 driver (open strata c09/c10/c14 and coarse c08/c11 branches; not needed for the closed bounds):
python3 scripts/run_phase2.py

# Phase 3 (c11 + c08): Phase-2 c08 b0 leaf + replay, then all leaves, covers, audit:
python3 scripts/phase3/prepare_b0.py && python3 scripts/phase3/run_all.py && python3 scripts/phase3/verify_phase3.py
```
