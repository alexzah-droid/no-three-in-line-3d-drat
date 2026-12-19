I found **all nine order-four classes**, including the missing `C2v_axis` and `C2v_mixed`. I also obtained independently checked UNSAT results for **five complete symmetry strata**, using 40 CNFs and approximately 547 MB of binary DRAT proofs.

**File limitation:** The workspace is mounted read-only. The editor rejected the write to `drat/astra_drat_plan.md`, which remains empty. I ran the experiments in memory, so the proofs must be regenerated for archival. The complete Markdown plan follows.

---

# SAT/DRAT certification plan for \(a_3(8)\)

## 1. Complete subgroup classification

Let \(\bar x=7-x\), and similarly for \(y,z\). Use these generators on \(\{0,\ldots,7\}^3\).

| Symbol | Image of \((x,y,z)\) |
|---|---|
| \(R_z\) | \((\bar x,\bar y,z)\) |
| \(R_x\) | \((x,\bar y,\bar z)\) |
| \(I\) | \((\bar x,\bar y,\bar z)\) |
| \(M_x\) | \((\bar x,y,z)\) |
| \(M_y\) | \((x,\bar y,z)\) |
| \(M_z\) | \((x,y,\bar z)\) |
| \(s\) | \((y,x,z)\) |
| \(d\) | \((y,x,\bar z)\) |
| \(Q\) | \((\bar y,x,z)\) |
| \(U\) | \((\bar y,x,\bar z)\) |
| \(P\) | \((y,z,x)\) |

### All nine order-four classes

Here \(n_j\) counts size-\(j\) orbits, \(q=[N_{O_h}(H):H]\), and \(c\) counts conjugate subgroups. The final column gives Kudriashov's published feasible value.

| Kudriashov | Class | Generators | \(n_1\) | \(n_2\) | \(n_4\) | \(q\) | \(c\) | Best |
|---|---|---|---:|---:|---:|---:|---:|---:|
| c07 | C2h_axis | \(R_z,I\) | 0 | 0 | 128 | 4 | 3 | 88 |
| c08 | C2h_diag | \(d,I\) | 0 | 32 | 112 | 2 | 6 | 94 |
| c09 | D2_axis | \(R_z,R_x\) | 0 | 0 | 128 | 12 | 1 | 92 |
| c10 | D2_diag | \(R_z,d\) | 0 | 0 | 128 | 4 | 3 | 92 |
| c11 | C2v_diag | \(s,R_z\) | 0 | 64 | 96 | 4 | 3 | 94 |
| c12 | **C2v_mixed** | \(s,M_z\) | 0 | 32 | 112 | 2 | 6 | 90 |
| c13 | **C2v_axis** | \(M_x,M_y\) | 0 | 0 | 128 | 4 | 3 | 84 |
| c14 | S4 | \(U\) | 0 | 0 | 128 | 4 | 3 | 92 |
| c15 | C4 | \(Q\) | 0 | 0 | 128 | 4 | 3 | 88 |

The two bold rows are missing from `orbit_cadical_blitz.py`.

Every row satisfies \(n_1+2n_2+4n_4=512\).

The suffixes distinguish embeddings of the same Schoenflies group in the cube. For c12, the two perpendicular mirrors consist of one coordinate mirror and one diagonal mirror.

The class identifiers were matched against [Kudriashov's enumeration](https://github.com/iwasborninbali/a399138-witnesses/blob/d8b4e9f6e1734c02d4abfd3c6b498ac7e1023bcd/strata/cube_strata.py) and [published \(n=8\) results](https://github.com/iwasborninbali/a399138-witnesses/blob/d8b4e9f6e1734c02d4abfd3c6b498ac7e1023bcd/strata/n8_results.json). All nine had status `FEASIBLE` after approximately 2,400 seconds each.

### Completeness verification

I independently enumerated the 48 signed coordinate permutations and computed

\[
\mathcal H_4=\{\langle g,h\rangle:g,h\in O_h,\ |\langle g,h\rangle|=4\}.
\]

Every group of order four is cyclic or Klein four, so two generators suffice.

The enumeration returned **31 distinct subgroups and nine conjugacy classes**. The nine displayed representatives have pairwise disjoint conjugacy classes, whose sizes sum to

\[
3+6+1+3+3+6+3+3+3=31.
\]

For each representative, direct enumeration of all \(g\) satisfying \(gHg^{-1}=H\) gives the displayed normalizer index.

The size-two orbits occur precisely on the following planes.

- c08 has \(x+y=7\).
- c12 has \(x=y\).
- c11 has both \(x=y\) and \(x+y=7\).

The two planes in c11 are disjoint on the integer grid. Coordinate mirrors and inversion have no fixed grid points.

### C3v, c18

Take \(H=\langle P,s\rangle\cong S_3\), acting by coordinate permutations.

| Orbit size | Count | Points |
|---:|---:|---:|
| 1 | 8 | 8 |
| 3 | 56 | 168 |
| 6 | 56 | 336 |
| **Total** | **120** | **512** |

Here \(q=2\), with inversion representing the nonidentity coset. Kudriashov obtained 93.

The singleton orbits are \((i,i,i)\). At most two can be selected. Exact size 95 requires exactly two by reduction modulo three.

**Important coverage correction.** Searching only \(s=2\) does not by itself exclude every invariant set of size at least 95. Section 4 gives a complete cover.

## 2. Geometry CNF

The existing `build_grid(8)` correctly enumerates 9,268 maximal primitive lattice lines containing at least three points.

| Length | Lines |
|---:|---:|
| 3 | 6,600 |
| 4 | 1,992 |
| 5 | 168 |
| 6 | 144 |
| 7 | 120 |
| 8 | 244 |

These generate exactly 36,992 point triples.

For each line, calculate \(m_i=|L\cap O_i|\). The constraint is

\[
\sum_i m_ix_i\le2.
\]

Its irredundant negative CNF on the original variables consists of:

1. \(\neg x_i\) whenever \(m_i\ge3\).
2. \(\neg x_i\lor\neg x_j\) for distinct surviving orbits whenever \(m_i+m_j\ge3\).
3. \(\neg x_i\lor\neg x_j\lor\neg x_k\) for triples of surviving multiplicity-one orbits.

Deduplicate globally, then remove every clause containing a smaller forbidden clause. These are precisely the inclusion-minimal forbidden selections.

I checked equality against the existing point-triple substitution for all ten groups.

### Exact geometry fingerprints

| Class | Original clauses | Minimal binaries | Minimal ternaries |
|---|---:|---:|---:|
| C2h_axis | 8,462 | 252 | 7,908 |
| C2h_diag | 9,285 | 188 | 8,906 |
| D2_axis | 8,786 | 144 | 8,510 |
| D2_diag | 8,862 | 128 | 8,516 |
| C2v_diag | 9,460 | 320 | 8,244 |
| C2v_mixed | 8,723 | 368 | 7,760 |
| C2v_axis | 7,832 | 432 | 6,576 |
| S4 | 8,944 | 104 | 8,640 |
| C4 | 8,312 | 272 | 7,272 |
| C3v | 6,542 | 284 | 5,996 |

No geometry units occur in these ten instances.

### Direct ternaries versus sequential counters

A line contains at most eight distinct orbits. PySAT's sequential at-most-two encoding has the following costs.

| Distinct singleton multiplicities | Direct ternaries | Sequential clauses |
|---:|---:|---:|
| 3 | 1 | 1 |
| 4 | 4 | 8 |
| 5 | 10 | 13 |
| 6 | 20 | 18 |
| 7 | 35 | 23 |
| 8 | 56 | 28 |

Use direct ternaries by default. The alternative tested below replaces each distinct multiplicity-one list of length at least six with a sequential at-most-two encoding, retaining all required binaries.

Actual full-instance measurements with binary proof logging and independent replay follow.

| Instance and encoding | Solve s | Verify s | DRAT MB |
|---|---:|---:|---:|
| C2h_axis, direct | 87.31 | 156.74 | 97.96 |
| C2h_axis, sequential ≥6 | 99.29 | 170.99 | 111.69 |
| C2v_axis, direct, global counter | 24.75 | 33.18 | 36.16 |
| C2v_axis, sequential ≥6, global counter | 4.18 | 3.53 | 7.58 |
| C2v_axis, direct, layer totalizers | **0.14** | **0.17** | **0.28** |
| C2v_axis, sequential ≥6, layer totalizers | 0.16 | 0.20 | 0.35 |

There is no universal winner. The strongest improvement came from exploiting layer capacities.

## 3. Cardinality and compression

### Exact trimming theorem

Suppose all orbit sizes belong to \(\{2,4\}\). Every invariant admissible set of size at least 96 contains an invariant admissible subset of size exactly 96.

**Proof.** While the size is at least 100, remove one size-four orbit if available, otherwise remove two size-two orbits. Each operation preserves invariance and admissibility. Eventually the size is 96 or 98. At 98, reduction modulo four guarantees a size-two orbit. Remove it. ∎

Consequently the two *existence problems* are equivalent. Their satisfying assignments need not coincide.

Let \(a,b\) count selected size-four and size-two orbits. Exact size 96 gives

\[
2a+b=48,\qquad b\equiv0\pmod2.
\]

For each admissible even \(b\), independently certify

\[
\sum_{|O_i|=4}x_i\ge24-b/2,\qquad
\sum_{|O_i|=2}x_i\ge b.
\]

Overlapping branches are sound. Equality constraints are unnecessary.

Every diagonal plane contains at most 16 selected points by partitioning it into eight parallel lines. Thus the exhaustive branch lists are particularly short.

| Class | Values of \(b\) |
|---|---|
| C2h_diag | 0, 2, 4, 6, 8 |
| C2v_mixed | 0, 2, 4, 6, 8 |
| C2v_diag | 0, 2, 4, 6, 8, 10, 12, 14, 16 |

### Duplicated literals

The alternative single inequality is

\[
\operatorname{AtLeast}
([x_i,x_i]_{|O_i|=4}\mathbin{+\!\!+}
[x_j]_{|O_j|=2},48).
\]

Repeated literals are sound through substitution in an ordinary cardinality encoding. I exhaustively checked small weighted examples with `totalizer`, `kmtotalizer` and `seqcounter` in the installed PySAT version. The current alias construction is also sound.

For c12, with the column compression below, both monolithic totalizer and kmtotalizer exceeded 115 seconds at the actual target. All five sequential-counter branches together required 69.49 seconds of solving.

A matched restricted c12 benchmark fixing orbit IDs 8 and 19 additionally gave:

| Encoding | Total solve s | Total verification s | DRAT MB |
|---|---:|---:|---:|
| Duplicated totalizer | 5.16 | 5.94 | 10.00 |
| Duplicated kmtotalizer | 5.59 | 6.36 | 11.61 |
| Duplicated sequential | 7.47 | 9.07 | 14.71 |
| Five totalizer branches | 2.89 | 3.11 | 6.53 |
| **Five sequential branches** | **2.20** | **2.37** | **5.55** |

The fixed-orbit experiment is only a performance comparison.

### Recommended column compression for c07 and c12

Both groups contain \(M_z\). Group orbit variables with the same horizontal projection modulo the induced horizontal subgroup.

- c07 yields 32 groups of four variables.
- c12 yields 36 groups of four variables, comprising 28 groups of weight four and eight groups of weight two.

At most one variable in each group can be true. Any two would select four points on a vertical line.

Keep the existing geometry binaries and introduce

\[
y_C\leftrightarrow\bigvee_{i\in C}x_i.
\]

Encode this with one clause \(\neg y_C\lor\bigvee_{i\in C}x_i\) and the four implications \(x_i\Rightarrow y_C\).

Count the \(y_C\) variables instead. For c07 this reduces the cardinality input from 128 to 32 variables.

## 4. Complete, experimentally verified case covers

### c13 — C2v_axis

Each \(z\)-layer has 16 four-point orbits indexed by folded coordinates \(0\le x,y\le3\).

Four selected orbits would require distinct folded rows and columns. Therefore they form a permutation of four coordinates.

I exhaustively checked all \(4!=24\) permutations using integer cross products. Every expanded 16-point set contains at least eight collinear triples.

Hence every layer contains at most three orbits. Reaching 96 forces exactly three in every layer.

**Encoding:** direct geometry plus eight separate totalizer lower bounds of three on the 16 variables in each layer.

Result: **640 variables, 8,488 clauses, 282,554 proof bytes, VERIFIED**.

### c15 — C4

Each horizontal layer has 16 orbit variables and capacity four selected orbits.

Independent enumeration gives exactly eight admissible four-orbit patterns per layer.

Use the following exhaustive cover:

1. Require at least three selected orbits in every layer, using eight totalizers.
2. Otherwise some layer must contain four selected orbits. Use \(M_z\) to put such a layer at \(z=0,1,2,3\), and \(s\) to choose one representative of each mirror pair of patterns.

With the existing one-based orbit numbering, the four representative patterns at \(z=0\) are

```text
17 25 65 73
17 33 65 73
17 33 73 89
17 33 81 89
```

Add \(z\) to each ID for the corresponding layer. Assert those four positive units and a global totalizer lower bound of 24.

I independently checked that these 16 representatives cover all 64 layer-pattern combinations under the normalizer.

**All 17 cases verified.**

### c12 — C2v_mixed

Use column compression, sequential at-most-two on multiplicity-one lists of length at least six, and separate sequential lower bounds for the two orbit weights.

| \(b\) | \(a\) | Solve s | Verify s | DRAT MB |
|---:|---:|---:|---:|---:|
| 0 | 24 | 0.40 | 0.38 | 0.96 |
| 2 | 23 | 1.94 | 1.90 | 4.19 |
| 4 | 22 | 10.06 | 12.38 | 18.51 |
| 6 | 21 | 56.79 | 83.32 | 79.78 |
| 8 | 20 | 0.30 | 0.34 | 0.88 |

**All five cases verified.**

### c07 — C2h_axis

Use direct geometry, 32 compressed column variables and a totalizer lower bound of 24.

Result: **320 variables, 8,977 clauses, 97,960,163 proof bytes, VERIFIED**.

The original 104-second run did not enable proof logging. This experiment provides an independent proof-producing replication.

### c18 — C3v

Write \(s,t,u\) for selected orbit counts of sizes 1, 3 and 6.

An exact 95-point set satisfies

\[
s=2,\qquad t+2u=31.
\]

Each size-three orbit contributes exactly one point to \(x=y\), each singleton contributes one and each size-six orbit contributes zero. Therefore \(s+t\le16\).

Use two families of branches.

| Family | Singleton constraint | \(t\) | Lower bound on \(u\) |
|---|---|---|---|
| Exact-95 cover | \(s=2\) | 1,3,5,7,9,11,13 | \((31-t)/2\) |
| Remaining cover | \(s=0\) | 0,2,4,6,8,10,12,14,16 | \((32-t)/2\) |

Use `CardEnc.equals` with a totalizer for \(s=2\), negative units for \(s=0\), and sequential lower bounds on the remaining orbit counts.

**Coverage proof.** If the nonsingleton contribution is at least 96, remove all singletons and trim the remaining scaled weights \(1,2\) to exactly 32. Otherwise that contribution must equal 93, and reaching 95 forces two singletons. The plane bound gives precisely the displayed ranges.

**All 16 cases verified**, including all seven exact-95 branches.

## 5. Sound normalizer symmetry breaking

For every group, choose the orbit

\[
A=H(0,1,2).
\]

The point \((0,1,2)\) has trivial stabilizer in \(O_h\). Consequently its orbit variable has exactly \(q=[N(H):H]\) distinct normalizer images.

Add

\[
\boxed{\neg x_B\lor x_A
\quad\text{for every } B\in N(H)A\setminus\{A\}.}
\]

This costs \(q-1\) binary clauses.

**Proof.** If the normalizer orbit contains no selected variable, every added clause holds. Otherwise apply a normalizer element mapping a selected variable to \(A\). The transformed configuration remains invariant, admissible and of the same cardinality.

Do not force \(x_A=1\) unconditionally. Do not combine independent anchor constraints without proving that a single group element can satisfy them simultaneously.

For a fixed-pattern branch, restrict additional symmetry breaking to its stabilizer. The successful experiments above used no generic anchor clauses.

## 6. Ranking and five-core schedule

### Measured target-level results

Ranked by aggregate solving plus independent checking time.

| Rank | Class | CNFs | Solve s | Verify s | Binary DRAT MB |
|---:|---|---:|---:|---:|---:|
| 1 | C2v_axis | 1 | 0.14 | 0.17 | 0.28 |
| 2 | C4 | 17 | 61.37 | 72.60 | 151.83 |
| 3 | C2v_mixed | 5 | 69.49 | 98.31 | 104.32 |
| 4 | C2h_axis | 1 | 87.31 | 156.74 | 97.96 |
| 5 | C3v | 16 | 129.74 | 202.70 | 192.71 |
| **Total** | | **40** | **348.05** | **530.53** | **547.10** |

Every listed CNF returned UNSAT and passed `drat-trim`.

### Remaining ranking

These ranks are provisional. All five timed out at \(K=108\) under a 30-second cap with direct geometry and a single totalizer. A matched \(K=120\) benchmark produced the following ordering.

| Rank | Class | \(K=120\) solve s | Recommended \(K=96\) strategy |
|---:|---|---:|---|
| 6 | D2_axis | 0.71 | Direct, totalizer, 11 anchor binaries |
| 7 | S4 | 1.49 | Direct, totalizer, 3 anchor binaries |
| 8 | D2_diag | 2.73 | Direct, totalizer, 3 anchor binaries |
| 9 | C2h_diag | 3.87 | Five weight branches |
| 10 | C2v_diag | 5.34 | Nine weight branches |

The \(K=120\) measurements establish relative performance only at that threshold.

### Recommended allocation for a fresh 25-minute run

Use five single-threaded worker processes. Every verification occupies a worker slot.

| Worker | First assignment | Subsequent assignment |
|---|---|---|
| 1 | c07 | D2_axis |
| 2 | c12, hardest branch first | S4 |
| 3 | c18, \(s=2\) family | D2_diag |
| 4 | c18, \(s=0\) family | C2h_diag |
| 5 | c13, then all c15 cases | C2v_diag |

- **0–360 s:** regenerate and archive the five verified covers. Start subsequent assignments as workers become free.
- **360–1,050 s:** prioritize additional complete covers. For c08 and c11, start with the published-witness neighborhoods \(b=6,4\) and \(b=10,8\), respectively.
- **1,050–1,500 s:** prioritize pending verification and short unfinished branches. Reduce new solver launches when insufficient replay time remains.

Use a shared queue and redistribute idle workers. The measured verification cost exceeds solving cost, so reserve substantial capacity for replay.

## 7. Publication-grade proof protocol

### Required changes to `orbit_cadical_blitz.py`

1. Materialize the complete DIMACS CNF, including every branch unit, cardinality clause and symmetry breaker.
2. Use deterministic orbit ordering by minimum lexicographic grid point. Sort binary and ternary clauses by their positive orbit-ID tuples.
3. Manage auxiliary IDs globally using `top_id`.
4. Enable proof tracing before adding clauses.
5. Replace the unsupported `threading.Timer(..., solver.interrupt)` mechanism. The installed `Cadical195.interrupt()` raises `NotImplementedError`, as confirmed in `logs/oc_C2h_axis.log`. Use process-level deadlines.
6. Treat timeout, interruption, checker failure and resource exhaustion as `UNKNOWN`.

### Efficient binary proof extraction

For the installed PySAT 1.9.dev27 wrapper, `get_proof()` decodes binary proof data into a Python list of strings. Large proofs are more efficiently copied directly from the trace file.

```python
import shutil
from pysat.solvers import Cadical195, pysolvers

with Cadical195(with_proof=True) as solver:
    solver.append_formula(clauses)
    result = solver.solve()

    if result is False:
        pysolvers.flushpr(solver.prfp)
        solver.prfile.seek(0)
        with open(proof_path, "wb") as out:
            shutil.copyfileobj(solver.prfile, out)
```

This uses version-specific PySAT internals. Pin the version and test extraction on a small UNSAT instance first.

Verify the binary proof independently:

```bash
./drat/drat-trim instance.cnf instance.drat -i > instance.verify.log
```

Require exit status zero **and** an exact `s VERIFIED` result. The checker inspected here is `marijnheule/drat-trim` commit `2e3b2dc0ecf938addbd779d42877b6ed69d9a985`.

### Archive checklist

For every branch retain:

- DIMACS, binary DRAT, checker log and SHA-256 digests.
- Generator tuple, orbit mapping, branch bounds and symmetry constraints.
- Generator source, dependency versions and checker commit.
- Solver and verification timings.
- A complete branch manifest with the mathematical coverage argument.

For SAT, expand the model and independently verify distinctness, coordinate range, invariance, cardinality and all integer cross products.

## 8. Scope of the resulting theorem

After regenerating and archiving the five complete covers, the supported statement is

\[
\max\{|S|:S\text{ admissible and }H\text{-invariant}\}
\le94
\]

for \(H\) conjugate to C2h_axis, C2v_axis, C2v_mixed, C4 or C3v.

This would close five strata that remained open in [Kudriashov, §3.4](https://arxiv.org/pdf/2609.25133), including four order-four classes.

The unrestricted value \(a_3(8)\) remains unresolved. The published lower bound is 94.

---

**Bottom line:** Prioritize reproducing the five complete covers. Their measured aggregate cost was only **879 core-seconds**, including verification, leaving considerable capacity in a fresh 7,500-core-second campaign. The remaining five strata require further work.