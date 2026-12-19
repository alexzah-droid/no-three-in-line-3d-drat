# Report: 46-Pairs + 3-Unmatched & 45-Pairs + 5-Unmatched Rust Campaign on $[8]^3$ ($a_3(8)$, OEIS A399138)

> **NOTE (v1.0.0 scripts):** the `/workspace/no3inline-3d/...` paths below are archival locations from the original run. Use the repo-relative defaults (`scripts/drat/`, `scripts/phase3/`, `N3L_DRAT_DIR`) described in the root README.

**Date:** 2026-12-19  
**Directory:** `/workspace/no3inline-3d/search46p3/`  
**Result:** **No $K ge 95$ (`excess = 0`) found.** Best non-excluded configuration reached **$K = 94$** (`C2_diag` 46+2 / 45+4 outside all 48 cube images of the three known basins).

---

## 1. Astra 6.3 (`gpt-6.3-astra`, `xhigh`) Architecture

Full design saved in `/workspace/no3inline-3d/search46p3/astra_46p3_design.md`. Key components implemented in zero-dependency Rust (`/workspace/no3inline-3d/search46p3/src/main.rs`, compiled with `--release -C target-cpu=native -C lto=fat`):

1. **Exact Incremental Pair-Space State & $O(1)$ Swap Formula:**
   - Flat CSR line geometry for $[8]^3$: 512 points, 9,268 maximal lines ($ge 3$ points), 32,264 point-line incidences, 36,992 forbidden collinear triples.
   - Exact pair updates exploiting involution symmetry (`mirror_line`, deduplicated `impact[l]`, fixed-plane weight $w = 1 + [	ext{mate}[q]=q land 
eg	ext{shared}]$).
   - Constant-time exact excess prediction for swapping pair $i 	o j$:
     $$X' = X + 2igl(r(j) - b(i) - h(i,j)igr)$$
     using only two line lookups `line(i, j)` and `line(g(i), j)`.
2. **Exact Completion Oracle on $G_{	ext{free}}(S)$:**
   - Extracts $F(S) = 	ext{bucket}[0] setminus 	ext{occ}$ and builds the exact compatibility graph $(u, v) in E iff c_{ell(u,v)} = 0$.
   - Specialized fast 3/4-clique search for 92-cores and exact DFS with dynamic collinearity exclusion (`!col[a][u]`) for 90-cores (target 5/6).
3. **Guided Objective & Move Engine:**
   - Phase A: pair-space Tabu with kicks to reach `ex == 0`.
   - Phase B: legal-swap enumeration ($r(j) le 2$) maximizing
     $$Q = 256M + 24f + 8e + 12e_	imes + 6min(w,32) + 4n_1 + n_2 - P_{	ext{basin}},$$
     coupled with **targeted two-pair blocker-cover swaps** ($1 le r(j) le 4$), **barrier crossing** ($x in {1,2}$), and **drop-one-pair 45+5 exact repair probes** (every 4th valid 92-core + all 46 removals on stagnation or new elite).
4. **48-Mask Exact Basin Exclusion:**
   - Astra verified that every valid 95-point witness must have $|S_{95} setminus A| ge 8$ ($|S_{95} cap A| le 87$) for all 48 distinct $O_h$ cube images $A$ of the three known basins ($U = S_{	ext{ours}} cup gS_{	ext{ours}}$: 24 masks; `c08`: 12 masks; `c11`: 12 masks).
   - Applied both exact feasibility pruning and quadratic penalty $P_{	ext{basin}} = 40max(0, 	ext{overlap} - 76)^2$.

---

## 2. Pre-Run Verification (`--test`)

Before the 20-minute $[8]^3$ campaign, `./target/release/search46p3 --test` passed all independent checks:
- **1,000 random swaps + full recount** of `cnt`, `ex`, `raw`, `bad`, and `bucket[0..3]` across all 5 involutions (`C2_diag`, `C2_z`, `Ci`, `Cs_diag`, `Cs_axis`) on **$m = 6, 7, 8$** — 0 mismatches.
- **Exact completion oracle vs. brute-force 3D integer cross products** on 30 valid paired cores each for **$m = 6$** (24 pairs) and **$m = 7$** (32 pairs) — 0 collinear triples and 100% match with brute-force maximum compatible subset size.
- **Basin mask loader on $m = 8$:** confirmed 9,268 maximal lines, **48** distinct exclusion masks, and 3 seeds.

---

## 3. 20-Minute 3-Core Campaign Results

**Run parameters:** 3 worker threads, 20 epochs $	imes$ 60 s = **1,220 s wall time (~3,660 CPU-s)**.  
**Log:** `/workspace/no3inline-3d/search46p3/run_46p3.log`.

| Worker & Mode | Restarts | Valid Cores | Distinct Cores | Drop-1-Pair 90-Probes | 2-Pair Hits | Max $|F|$ (non-excl.) | Max $|E|$ | Max $M_{92}$ | Max $M_{90}$ | Best $K$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| W0 `C2_diag 46+3` | 31,540 | 43,680 | 12,571 | 660,936 | 14,990 | 2 | 1 | 2 | 4 | **94** |
| W0 `C2_diag 45+5` | 15,689 | 68,333 | 54,616 | — | 69,735 | 6 | 9 | — | 3 | 93 |
| W1 `C2_z 46+3` | 30,032 | 46,344 | 11,888 | 577,900 | 12,436 | 0 | 0 | 0 | 3 | 93 |
| W1 `C2_z 45+5` | 14,969 | 73,384 | 57,368 | — | 77,631 | 6 | 11 | — | 3 | 93 |
| W2 `Ci 46+3` | 17,053 | 24,821 | 4,817 | 421,972 | 8,497 | 0 | 0 | 0 | 0 | 92 |
| W2 `Ci 45+5` | 6,189 | 17,381 | 14,624 | — | 20,731 | 4 | 4 | — | 2 | 92 |
| W2 `Cs_diag 45+5` | 14,693 | 10,487 | 1,399 | — | 8,200 | 3 | 1 | — | 2 | 92 |
| W2 `Cs_axis 46+3` | 4,033 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total / Max** | **134,198** | **284,430** | **157,283** | **1,660,808** | **212,220** | **6** | **11** | **2** | **4** | **94** |

---

## 4. Key Takeaways

1. **Extreme saturation of 92-point paired cores outside known basins:** Across **29,276 distinct valid 92-point paired cores** (`C2_diag`, `C2_z`, `Ci`), almost every non-excluded 92-core had $|F(S_{92})| = 0$; only `C2_diag` reached $|F| = 2, |E| = 1, M_{92} = 2$ (yielding a new non-excluded $K = 94$, also reached as $90+4$ via drop-one-pair probing). None reached $|F| ge 6$ (the theoretical minimum required for a genuinely asymmetric 3-point completion under a fixed-point-free involution).
2. **90-point paired cores (`45+5`):** Across **128,007 distinct 90-cores** plus **1,660,808 drop-one-pair 90-probes**, the largest non-excluded free sets reached $|F| = 6$ (`C2_diag`: $|E| = 9$, `C2_z`: $|E| = 11$) with maximum compatible subset $M_{90} = 4$ ($K = 94$) on `C2_diag` and $M_{90} = 3$ ($K = 93$) on `C2_z`, never reaching $M_{90} = 5$ ($K = 95$).
3. **`Cs_axis` rigidity:** Over 4,033 restarts, `Cs_axis` produced 0 valid 46-pair cores, indicating $a_3(8) < 92$ (or extreme rarity) in the `Cs_axis` stratum.
4. **Conclusion:** Together with the prior LNS and Orbit-CNF results, this 1.95-million-core exact completion sweep provides strong empirical evidence that if $a_3(8) ge 95$ exists, it is unlikely to sit close to a 46-pair or 45-pair involution core under any of the five $O_h$ involutions.
