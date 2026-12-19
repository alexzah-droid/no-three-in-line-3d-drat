**Both c11 and c08 are now completely certified UNSAT.** I implemented and executed the strategy in your workspace, completing the first full audit in approximately 28 minutes.

This makes c11 the sixth and c08 the seventh closed symmetry stratum.

## 1. Verified results

Every listed certificate passed `drat-trim -i` with **exit code 0 and exact `s VERIFIED`**.

| Stratum | Coverage | Verified CNFs | Binary DRAT |
|---|---|---:|---:|
| c11 | All 9 branches | 23/23 | 256.3 MB |
| c08 | b=0, Phase 2 replay | 1/1 | 89.4 MB |
| c08 | b=2 | 96/96 | 200.8 MB |
| c08 | b=4 | 111/111 | 886.6 MB |
| c08 | b=6 | 118/118 | 3,874.4 MB |
| c08 | b=8 | 18/18 | 68.9 MB |
| **Total** | **Both strata closed** | **367/367** | **5.38 GB** |

Ten additional DRAT certificates verify local pattern exhaustiveness and binary cube covers.

## 2. The decisive improvements

### c11 — split by dense layers

Exhaustive enumeration of the 20 orbit variables in one layer established

\[
a_z\le3,\qquad b_z\le2,\qquad 2a_z+b_z\le7.
\]

There are exactly **20 legal 14-point patterns** and 148 legal 12-point patterns.

This yields a much stronger global cover.

- **No 14-point layer:** Every layer must have exactly 12 points. One CNF.
- **Some 14-point layer:** Choose the smallest distance \(r=\min(z,7-z)\) among such layers. Apply \(M_z\) to place it at \(z=r\), then \(M_y\) to orient its unique size-2 orbit onto \(x+y=7\).
- For \(r=0,1\), enumerate the ten oriented patterns individually.
- For \(r=2,3\), retain the ten-pattern disjunction.

Total \(1+10+10+1+1=23\) CNFs. **No anchor binaries.** The slowest solve took only 16.61 seconds.

### c08 — diagonal patterns and column compression

Let \(d\) count selected size-4 orbits on \(x=y\). Exhaustive enumeration gives

| \(d\) | Legal patterns |
|---:|---:|
| 0 | 1 |
| 1 | 16 |
| 2 | 66 |
| 3 | 28 |
| ≥4 | 0 |

Compress the 96 off-diagonal variables into 12 vertical groups of eight, each contributing at most two selected orbits. This reduces the outer cardinality constraint to **24 unary threshold variables**.

For the \(b=8\) branch, the 36 legal anti-diagonal patterns reduce to 18 representatives under \(M_z\).

For other branches, \(M_z\) fixes every \(D\)-pattern setwise. A single consistent prefix lex-leader is therefore sound.

### Odd counts require no extra cases

Your reasoning is correct. Put \(k=\lfloor b/2\rfloor\). Then \(a\ge24-k\). Delete whole orbits to retain exactly \(24-k\) large and \(2k\) small orbits. Admissibility and invariance survive deletion.

## 3. Solver and cubing recommendations

The benchmark showed no consistent advantage from sorting networks or solver tuning. I retained default CaDiCaL195 with structurally compressed totalizers.

Seven difficult c08 cases received binary splits. Each child inherits the root CNF plus signed unit clauses. Both children are checked independently, and the conjunction of negated leaf paths has its own verified UNSAT certificate.

The runner supports adaptive propagation-based splitting, 120-second solving limits, separate checker limits, and bounded checker concurrency.

## 4. Files and reproduction

Everything is saved under `/workspace/no3inline-3d/drat_phase3/`.

- [Full mathematical plan and certification report](./no3inline-3d/drat_phase3/README.md)
- [CNF generator](./no3inline-3d/drat_phase3/strata.py)
- [Adaptive cubing](./no3inline-3d/drat_phase3/split.py)
- [Independent audit](./no3inline-3d/drat_phase3/audit.py)
- [Certificate manifest](./no3inline-3d/drat_phase3/manifest.json)

```bash
cd /workspace/no3inline-3d/drat_phase3

python3 audit.py
python3 cover.py --recheck
sha256sum --check --quiet checksums.sha256
```

All three checks passed. The one-command resume path also passed.

For a fresh replay of every geometric proof, run `python3 audit.py --replay`.

**Certified conclusion:** Every admissible set invariant under either of these subgroups, or their conjugates, has at most 94 points. The unrestricted global bound still requires closure of the remaining cases.