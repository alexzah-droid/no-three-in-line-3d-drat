# Order-4 $O_h$ & $C_{3v}$ Symmetry Strata DRAT Certification Report for $a_3(8)$

> **NOTE (v1.0.0 scripts):** the `/workspace/no3inline-3d/...` paths below are archival locations from the original run. Use the repo-relative defaults (`scripts/drat/`, `scripts/phase3/`, `N3L_DRAT_DIR`) described in the root README.

**Problem:** 3D no-three-in-line on $\{0,\dots,7\}^3$ ($m=8$, $a_3(8)$, OEIS `A399138`), compared against Kudriashov (`arXiv:2609.25133`, §3.4).
**Solver:** CaDiCaL 1.9.5 (`PySAT 1.9.dev27`, native binary DRAT output).
**Independent Checker:** `marijnheule/drat-trim` compiled from source with `gcc -O3` (`drat-trim <cnf> <drat> -i`, requiring exit code `0` and exact `s VERIFIED`).
**Compute budget:** Strict 5-core cap (~21 min total wall time across Phase 1 & Phase 2).
**Consultation:** Designed with Codex `gpt-6.3-astra` (`xhigh`), archived in `/workspace/no3inline-3d/drat/astra_drat_plan.md`.

---

## Executive Summary

- **5 complete symmetry strata are now strictly proved `UNSAT` and independently verified (`s VERIFIED`) by `drat-trim`** (40/40 CNFs, 535.55 MB binary DRAT):
  - **4 of the 9 order-4 conjugacy classes** at $K \ge 96$: **`C2v_axis` (`c13`)**, **`C4` (`c15`)**, **`C2v_mixed` (`c12`)**, and **`C2h_axis` (`c07`)**.
  - **`C3v` (`c18`)** at $K \ge 95$ (all 16 branches covering both $s=2$ exact-95 and $s=0$ $K \ge 96$).
  - **Certified Theorem:** For every $H \le O_h$ conjugate to `C2v_axis`, `C4`, `C2v_mixed`, `C2h_axis`, or `C3v`, every $H$-invariant admissible (no-three-in-line) subset $S \subset \{0,\dots,7\}^3$ satisfies $|S| \le 94$. All five strata remained open (`FEASIBLE` after ~2,400 s CP-SAT) in Kudriashov (`arXiv:2609.25133`).
- **6 additional weight-branch certificates verified `UNSAT` (`s VERIFIED`)** on two open order-4 strata (217.26 MB binary DRAT):
  - **`C2v_diag` (`c11`)**: 5/9 weight branches closed (`b = 0, 2, 4, 6, 16`); only `b = 8, 10, 12, 14` remain open.
  - **`C2h_diag` (`c08`)**: 1/5 weight branches closed (`b = 0`, i.e., no size-2 orbits); `b = 2, 4, 6, 8` remain open.
- **Total archived & verified certificates:** **46 / 57** CNFs `UNSAT` (`s VERIFIED`), **752.81 MB** binary DRAT proofs, **0 `SAT`**, **0 verification failures**.

---

## Complete Table of All 9 Order-4 $O_h$ Conjugacy Classes ($K \ge 96$) + $C_{3v}$ ($K \ge 95$)

Notation: $\bar{x} = 7 - x$. Generators: $R_z=(\bar x,\bar y,z)$, $R_x=(x,\bar y,\bar z)$, $I=(\bar x,\bar y,\bar z)$, $M_x=(\bar x,y,z)$, $M_y=(x,\bar y,z)$, $M_z=(x,y,\bar z)$, $s=(y,x,z)$, $d=(y,x,\bar z)$, $Q=(\bar y,x,z)$, $U=(\bar y,x,\bar z)$, $P=(y,z,x)$.

| Kud. | Stratum | Generators | Orbits $(n_1,n_2,n_4)$ or $(n_1,n_3,n_6)$ | Target $K$ | Symmetry Breaking / Cover | Status | Verified CNFs | Solve (s) | Verify (s) | DRAT (MB) | `drat-trim` Verdict |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|
| `c13` | **`C2v_axis`** | $M_x, M_y$ | $(0, 0, 128)$ | $\ge 96$ | Layer cap $\le 3$ (all $4!=24$ 4-orbit perms collinear) $\Rightarrow$ 3/layer | **UNSAT (CLOSED)** | **1 / 1** | 0.14 | 0.18 | 0.27 | **`s VERIFIED`** |
| `c15` | **`C4`** | $Q$ | $(0, 0, 128)$ | $\ge 96$ | 1 case ($\ge 3$/layer) + 16 $N(C_4)$-reduced 4-orbit layer reps (covering all 64) | **UNSAT (CLOSED)** | **17 / 17** | 67.50 | 73.90 | 144.80 | **`s VERIFIED` (17/17)** |
| `c12` | **`C2v_mixed`** | $s, M_z$ | $(0, 32, 112)$ | $\ge 96$ | 36-column compression ($M_z$) + weight cover $b\in\{0,2,4,6,8\}$ | **UNSAT (CLOSED)** | **5 / 5** | 94.93 | 135.49 | 113.28 | **`s VERIFIED` (5/5)** |
| `c07` | **`C2h_axis`** | $R_z, I$ | $(0, 0, 128)$ | $\ge 96$ | 32-column compression ($M_z=R_z I$), totalizer $\ge 24$ | **UNSAT (CLOSED)** | **1 / 1** | 96.53 | 156.48 | 93.42 | **`s VERIFIED`** |
| `c18` | **`C3v`** | $P, s$ | $(8, 56, 56)$ | $\ge 95$ | Plane-bound cover: 7 exact-95 ($s=2$) + 9 ($s=0, K\ge 96$) | **UNSAT (CLOSED)** | **16 / 16** | 146.48 | 224.43 | 183.78 | **`s VERIFIED` (16/16)** |
| `c11` | `C2v_diag` | $s, R_z$ | $(0, 64, 96)$ | $\ge 96$ | 3 normalizer anchor binaries on $H(0,1,2)$ + 9 weight branches $b\in\{0..16\}$ | **PARTIAL** | **5 / 9** | 707.65 | 168.26 | 132.02 | `s VERIFIED` ($b=0,2,4,6,16$); TIMEOUT ($b=8,10,12,14$ at 150s) |
| `c08` | `C2h_diag` | $d, I$ | $(0, 32, 112)$ | $\ge 96$ | 1 normalizer anchor binary on $H(0,1,2)$ + 5 weight branches $b\in\{0..8\}$ | **PARTIAL** | **1 / 5** | 860.08 | 103.40 | 85.24 | `s VERIFIED` ($b=0$); TIMEOUT ($b=2,4,6,8$ at 200s) |
| `c09` | `D2_axis` | $R_z, R_x$ | $(0, 0, 128)$ | $\ge 96$ | 11 normalizer anchor binaries on $H(0,1,2)$ + totalizer $\ge 24$ | TIMEOUT | 0 / 1 | 600.20 | — | — | TIMEOUT (600s cap) |
| `c10` | `D2_diag` | $R_z, d$ | $(0, 0, 128)$ | $\ge 96$ | 3 normalizer anchor binaries on $H(0,1,2)$ + totalizer $\ge 24$ | TIMEOUT | 0 / 1 | 600.21 | — | — | TIMEOUT (600s cap) |
| `c14` | `S4` | $U$ | $(0, 0, 128)$ | $\ge 96$ | 3 normalizer anchor binaries on $H(0,1,2)$ + totalizer $\ge 24$ | TIMEOUT | 0 / 1 | 600.23 | — | — | TIMEOUT (600s cap) |

---

## Key Mathematical & Encoding Soundness Notes

1. **Exactness of the 9 order-4 conjugacy classes:** Direct enumeration of all 48 elements of $O_h$ yields 31 distinct order-4 subgroups partitioned into 9 conjugacy classes of sizes $3+6+1+3+3+6+3+3+3=31$.
2. **Exact trimming theorem for $\{2,4\}$-orbit strata:** Any $H$-invariant admissible set of size $\ge 96$ contains an $H$-invariant admissible subset of size **exactly 96** (removing size-4 orbits or pairs of size-2 orbits until size is 96 or 98; at 98, parity mod 4 guarantees a size-2 orbit). Thus covering even $b$ with $\sum_{|O|=4} x_i \ge 24 - b/2$ and $\sum_{|O|=2} x_i \ge b$ is 100% sound and exhaustive.
3. **Normalizer anchor symmetry breaking:** Since $(0,1,2)$ has trivial stabilizer in $O_h$, $A = H(0,1,2)$ has $q = [N_{O_h}(H):H]$ distinct images under $N_{O_h}(H)$. Adding the $q-1$ binary clauses $\neg x_B \lor x_A$ for $B \in N_{O_h}(H)A \setminus \{A\}$ preserves satisfiability and cardinality.
4. **Archive & Reproducibility:**
   - All 46 verified DIMACS CNFs, binary DRAT proofs, and `drat-trim` logs: `/workspace/no3inline-3d/drat/proofs/`
   - Full SHA-256 manifest & timings: `/workspace/no3inline-3d/drat/manifest.json` and `/workspace/no3inline-3d/drat/results.jsonl`
   - Generator & verification scripts: `/workspace/no3inline-3d/drat/certify_strata.py` and `/workspace/no3inline-3d/drat/run_phase2.py`
   - `drat-trim` binary & source: `/workspace/no3inline-3d/drat/drat-trim`
