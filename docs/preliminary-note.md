# DRAT-Certified Symmetry-Stratum Bounds and Near-Symmetric Search for the 3D No-Three-In-Line Problem on $[8]^3$

> **Status:** Preliminary Technical Note (simplified companion summary for the public artifact repository; this is **not** the target arXiv LaTeX manuscript).  
> **Author:** Alex Zah (Alexander Zakharov)  
> **Date:** December 19, 2026

---

## 1. Problem Statement and Background

Let $[m]^3 = \{0, 1, \dots, m-1\}^3$ denote the $m \times m \times m$ integer cube grid. A subset $S \subseteq [m]^3$ is **admissible** (or *no-three-in-line*) if no three distinct points of $S$ are collinear in $\mathbb{R}^3$. The extremal function
$$a_3(m) = \max \bigl\{ |S| : S \subseteq [m]^3 \text{ is admissible} \bigr\}$$
is cataloged in the OEIS as [`A399138`](https://oeis.org/A399138).

For $m = 8$, the grid $[8]^3$ contains $512$ points, $9{,}268$ maximal lines containing at least $3$ grid points, $32{,}264$ point-line incidences, and $36{,}992$ forbidden collinear triples. The trivial planar bound gives $a_3(8) \le 128$, while the best known lower bound is $a_3(8) \ge 94$ (realized by multiple distinct basins; see `witnesses/best_a3_8.json` and `witnesses/best_a3_8_basin2.json`, each independently verified over all $\binom{94}{3} = 134{,}044$ triples).

In Kudriashov (`arXiv:2609.25133`, §3.4), symmetry-restricted search over subgroups $H \le O_h$ of the $48$-element cube symmetry group closed several larger symmetry strata using CP-SAT, but left the order-$4$ conjugacy classes and $C_{3v}$ open (`FEASIBLE` after roughly $2{,}400$ seconds of CP-SAT runtime without proving unsatisfiability).

In this preliminary note we summarize two complementary advances on $[8]^3$:
1. **Machine-checked DRAT proofs** strictly closing **5 complete symmetry strata** (`C2v_axis`, `C4`, `C2v_mixed`, `C2h_axis`, and `C3v`) to $|S| \le 94$, plus **6 partial weight branches** on `C2v_diag` and `C2h_diag`.
2. **A 20-minute exact-completion Rust search** (`search46p3`) testing **157,283 distinct valid paired cores** and **1,660,808 exact drop-one-pair probes** for asymmetric completions ($46\text{ pairs} + 3$ and $45\text{ pairs} + 5$) across all 5 involutions of $O_h$ outside all 48 cube images of the three known $K=94$ basins.

---

## 2. Main Certified Theorem

Direct enumeration of $O_h$ ($|O_h| = 48$) yields $31$ distinct subgroups of order $4$, partitioned into $9$ conjugacy classes of sizes $3+6+1+3+3+6+3+3+3 = 31$. Together with $C_{3v}$ (order $6$, Kudriashov class `c18`), these form the 10 target strata of our DRAT campaign.

**Theorem 1 (DRAT-Certified Symmetry-Stratum Bounds).**  
*Let $H \le O_h$ be conjugate to any of the five subgroups `C2v_axis` (`c13`), `C4` (`c15`), `C2v_mixed` (`c12`), `C2h_axis` (`c07`), or `C3v` (`c18`). Then every $H$-invariant admissible subset $S \subset \{0,\dots,7\}^3$ satisfies $|S| \le 94$.*

*Proof summary.* For each of the four order-$4$ strata, every orbit of $H$ on $[8]^3$ has size $2$ or $4$, so $|S|$ is automatically even; ruling out $|S| \ge 96$ therefore proves $|S| \le 94$. For `C3v` (`c18`), orbits have sizes $1, 3, 6$ (with orbit counts $(n_1, n_3, n_6) = (8, 56, 56)$), and the plane-bound case split exhaustively covers both $|S| = 95$ ($s = 2$ fixed points) and $|S| \ge 96$ ($s = 0$ fixed points). Each resulting DIMACS CNF formula is refuted by CaDiCaL 1.9.5 (`PySAT 1.9.dev27`) with native binary DRAT logging, and every proof is independently checked by `marijnheule/drat-trim` (commit `2e3b2dc0ecf9`, compiled with `gcc -O3`, flag `-i`) returning exit code `0` and `s VERIFIED`. $\square$

---

## 3. Reduction and Encoding Soundness

Four sound reductions make the SAT instances tractable while preserving exact unsatisfiability:

1. **Even-Orbit Trimming Lemma (for $\{2,4\}$-orbit strata).**  
   Suppose $H \le O_h$ has only orbits of sizes $2$ and $4$ on $[8]^3$, and $S \subset [8]^3$ is an $H$-invariant admissible set with $|S| \ge 96$. Removing size-$4$ orbits or pairs of size-$2$ orbits preserves $H$-invariance and admissibility until $|S| \in \{96, 98\}$. If $|S| = 98$, then $98 \equiv 2 \pmod{4}$ guarantees that $S$ contains at least one size-$2$ orbit, whose removal yields an $H$-invariant admissible subset of size **exactly $96$**. Consequently, partitioning by the even count $b$ of selected size-$2$ orbits with cardinality bounds
   $$\sum_{|O|=4} x_O \ge 24 - \frac{b}{2}, \qquad \sum_{|O|=2} x_O \ge b$$
   is sound and exhaustive for $|S| \ge 96$.

2. **Layer Caps and $N(C_4)$-Reduced Layer Representatives (`C2v_axis`, `C4`).**  
   For `C2v_axis` ($M_x, M_y$), every $4$-orbit lies in a constant-$z$ layer and any $4$ distinct orbits in one layer force a collinear triple, capping each of the $8$ layers at $\le 3$ orbits; reaching $24$ orbits forces exactly $3$ orbits per layer, collapsing the stratum to a single $0.14\text{ s}$ CNF. For `C4` ($Q$), either every layer has $\ge 3$ orbits (1 CNF) or some layer has $4$ orbits; reducing the $64$ possible $4$-orbit layer configurations modulo the normalizer $N_{O_h}(C_4)$ leaves $16$ representatives ($1 + 16 = 17$ CNFs total).

3. **Column Compression via $M_z$ (`C2h_axis`, `C2v_mixed`).**  
   When $M_z : (x,y,z) \mapsto (x,y,7-z)$ lies in $H$ (directly for `C2v_mixed`, or as $M_z = R_z I$ for `C2h_axis`), each vertical column of height $8$ is partitioned into $4$ symmetric pairs and can hold at most $2$ points (i.e., at most $1$ orbit). Compressing vertical columns into $32$ (`C2h_axis`) or $36$ (`C2v_mixed`) at-most-one groups yields compact totalizer encodings that solve in under $100\text{ s}$.

4. **Normalizer Anchor Symmetry Breaking.**  
   Because $p_0 = (0,1,2)$ has trivial stabilizer in $O_h$, its orbit $A = H(0,1,2)$ has $q = [N_{O_h}(H) : H]$ distinct images under the normalizer $N_{O_h}(H)$. For any non-empty $H$-invariant set intersecting this normalizer orbit, we may assume $A$ is selected; adding the $q - 1$ binary clauses $\neg x_B \lor x_A$ for $B \in N_{O_h}(H)A \setminus \{A\}$ preserves satisfiability and cardinality.

---

## 4. Complete Certification Summary (46 / 57 CNFs Verified)

Notation: $\bar{x} = 7 - x$. Generators: $R_z=(\bar x,\bar y,z)$, $R_x=(x,\bar y,\bar z)$, $I=(\bar x,\bar y,\bar z)$, $M_x=(\bar x,y,z)$, $M_y=(x,\bar y,z)$, $M_z=(x,y,\bar z)$, $s=(y,x,z)$, $d=(y,x,\bar z)$, $Q=(\bar y,x,z)$, $U=(\bar y,x,\bar z)$, $P=(y,z,x)$.

| Kud. | Stratum | Orbits | Target $K$ | Verified CNFs | Solve (s) | Verify (s) | DRAT (MB) | Outcome |
|---|---|---|---:|---:|---:|---:|---:|---|
| `c13` | **`C2v_axis`** | $(0, 0, 128)$ | $\ge 96$ | **1 / 1** | 0.14 | 0.18 | 0.27 | **CLOSED** (`s VERIFIED`) |
| `c15` | **`C4`** | $(0, 0, 128)$ | $\ge 96$ | **17 / 17** | 67.50 | 73.90 | 144.80 | **CLOSED** (`s VERIFIED`) |
| `c12` | **`C2v_mixed`** | $(0, 32, 112)$ | $\ge 96$ | **5 / 5** | 94.93 | 135.49 | 113.28 | **CLOSED** (`s VERIFIED`) |
| `c07` | **`C2h_axis`** | $(0, 0, 128)$ | $\ge 96$ | **1 / 1** | 96.53 | 156.48 | 93.42 | **CLOSED** (`s VERIFIED`) |
| `c18` | **`C3v`** | $(8, 56, 56)$ | $\ge 95$ | **16 / 16** | 146.48 | 224.43 | 183.78 | **CLOSED** (`s VERIFIED`) |
| `c11` | `C2v_diag` | $(0, 64, 96)$ | $\ge 96$ | **5 / 9** | 707.65 | 168.26 | 132.02 | PARTIAL ($b=0,2,4,6,16$ verified; $b=8,10,12,14$ timeout at 150 s) |
| `c08` | `C2h_diag` | $(0, 32, 112)$ | $\ge 96$ | **1 / 5** | 860.08 | 103.40 | 85.24 | PARTIAL ($b=0$ verified; $b=2,4,6,8$ timeout at 200 s) |
| `c09` | `D2_axis` | $(0, 0, 128)$ | $\ge 96$ | 0 / 1 | 600.20 | — | — | TIMEOUT (600 s cap) |
| `c10` | `D2_diag` | $(0, 0, 128)$ | $\ge 96$ | 0 / 1 | 600.21 | — | — | TIMEOUT (600 s cap) |
| `c14` | `S4` | $(0, 0, 128)$ | $\ge 96$ | 0 / 1 | 600.23 | — | — | TIMEOUT (600 s cap) |

- **5 completely closed strata:** **40 / 40** CNFs `s VERIFIED`, **535.55 MB** binary DRAT.
- **6 partial weight branches:** **6 / 14** CNFs `s VERIFIED`, **217.26 MB** binary DRAT.
- **Total:** **46 / 57** CNFs `s VERIFIED`, **752.81 MB** binary DRAT, **0** `SAT`, **0** checker failures (~21 min wall time on a 5-core cap).

---

## 5. Near-Symmetric Search: 46-Pairs + 3 & 45-Pairs + 5 (`search46p3`)

To probe whether a $K \ge 95$ configuration could exist slightly outside exact symmetry (as an involution-symmetric paired core augmented by 3 or 5 unmatched points), we implemented a zero-dependency Rust solver (`search46p3/src/main.rs`) featuring:

- Flat CSR geometry of $[8]^3$ (512 points, 9,268 maximal lines, 32,264 incidences, 36,992 collinear triples) with an $O(1)$ incremental pair-swap excess formula.
- An exact completion oracle on the free-point compatibility graph $G_{\text{free}}(S)$ (verified against brute-force 3D integer cross products on $m = 6, 7$, plus 1,000 random swap recounts on $m = 6, 7, 8$ with 0 mismatches).
- Exact exclusion of all **48** distinct $O_h$ images of the three known $K = 94$ basins (24 masks for $U = S_{\text{ours}} \cup gS_{\text{ours}}$, 12 for `c08`, 12 for `c11`), enforcing $|S_{95} \cap A| \le 87$.

Over **1,220 s** wall time on 3 worker threads (~3,660 CPU-s, 20 epochs $\times$ 60 s):

| Worker & Mode | Restarts | Valid Cores | Distinct Cores | Drop-1-Pair 90-Probes | 2-Pair Hits | Max $|F|$ | Best $K$ |
|---|---:|---:|---:|---:|---:|---:|---:|
| W0 `C2_diag 46+3` | 31,540 | 43,680 | 12,571 | 660,936 | 14,990 | 2 | **94** |
| W0 `C2_diag 45+5` | 15,689 | 68,333 | 54,616 | — | 69,735 | 6 | 93 |
| W1 `C2_z 46+3` | 30,032 | 46,344 | 11,888 | 577,900 | 12,436 | 0 | 93 |
| W1 `C2_z 45+5` | 14,969 | 73,384 | 57,368 | — | 77,631 | 6 | 93 |
| W2 `Ci 46+3` | 17,053 | 24,821 | 4,817 | 421,972 | 8,497 | 0 | 92 |
| W2 `Ci 45+5` | 6,189 | 17,381 | 14,624 | — | 20,731 | 4 | 92 |
| W2 `Cs_diag 45+5` | 14,693 | 10,487 | 1,399 | — | 8,200 | 3 | 92 |
| W2 `Cs_axis 46+3` | 4,033 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total / Max** | **134,198** | **284,430** | **157,283** | **1,660,808** | **212,220** | **6** | **94** |

No $K \ge 95$ configuration was found. Nearly every non-excluded 92-core was completely saturated ($|F| = 0$); only `C2_diag` reached $|F| = 2, M_{92} = 2$ (and $M_{90} = 4$ via drop-one-pair probing), yielding $K = 94$.

---

## 6. Reproducibility and Verification Artifacts

All artifacts required to audit and reproduce these results are included in this repository:
- `certificates/manifest.json` — SHA-256 hashes, variable/clause counts, and exact timings for all 57 CNF instances and all 46 binary DRAT proofs.
- `certificates/verified_cnfs_and_logs.tar.gz` — all 46 verified DIMACS `.cnf` files and their `drat-trim` `s VERIFIED` logs.
- `scripts/certify_strata.py` and `scripts/run_phase2.py` — complete CNF generation and DRAT verification pipeline.
- `scripts/verify_3d.py` — zero-dependency exact integer cross-product verifier for `witnesses/best_a3_7.json` ($|S|=74$), `witnesses/best_a3_8.json` ($|S|=94$), and `witnesses/best_a3_8_basin2.json` ($|S|=94$).
- `search46p3/` — standalone Rust implementation with `--test` verification suite.

### Open Directions
Closing the remaining 4 weight branches of `C2v_diag` ($b \in \{8,10,12,14\}$), 4 weight branches of `C2h_diag` ($b \in \{2,4,6,8\}$), and the three monolithic order-$4$ strata `D2_axis`, `D2_diag`, and `S4` (e.g., via Cube-and-Conquer splitting) would complete the DRAT certification of **all 9 order-4 conjugacy classes of $O_h$** on $[8]^3$.
