# Recommended architecture

Build a **pair-space Tabu solver with exact asymmetric completion**. Maintain a permanently symmetric 90/92-point core, search its neighborhood incrementally, and solve the remaining 5/3-point completion problem exactly at every valid core.

Three particularly useful findings from inspecting your witnesses and testing the geometry:

- The known 92-core has \((|F|,|E|,|N_1|)=(4,4,0)\), with \(G_F=C_4\).
- Its 90-point subcore has \(G_F=K_6\), but two forbidden collinear triples reduce the maximum compatible addition to four.
- **I verified a stronger basin exclusion cut for all three witnesses. Every valid 95 must contain at least eight points outside each known basin**, including all its cube images.

## 1. Data structures and incremental maintenance

### Static geometry

Encode \(p=64x+8y+z\). Generate maximal grid lines of length at least three using canonical primitive directions.

Exact geometry counts I measured:

| Quantity | Value |
|---|---:|
| Points | 512 |
| Maximal lines | 9,268 |
| Point-line incidences | 32,264 |
| Forbidden triples | 36,992 |
| Mean lines per point | 63.016 |
| Maximum lines per point | 145 |

Use flat storage throughout.

```rust
type P = u16;
type L = u16;
type Bits = [u64; 8];

struct Grid {
    line_of: Box<[[L; 512]]>, // 0 = no tracked line
    lines: Vec<[P; 8]>,
    len: Vec<u8>,
    start: [u32; 513],
    incident: Vec<L>,        // CSR
    line_mask: Vec<Bits>,
}
```

Reserve line zero as the empty sentinel, with count permanently zero.

### Exploit symmetry in the update itself

For each involution precompute:

```rust
struct Sym {
    mate: [P; 512],
    rep: [P; 512],           // min(p,g(p))
    pairs: Vec<P>,           // representatives p < g(p)
    mirror_line: Vec<L>,
    impact: Vec<[P; 8]>,     // unique orbit representatives
    impact_len: Vec<u8>,
}
```

Keep fixed points out of `pairs`, but include them in the completion search.

```rust
struct State {
    occ: Bits,               // physical occupied points
    selected: Vec<P>,        // 45 or 46 pair representatives
    cnt: Vec<u8>,            // physical line counts
    raw: [u8; 512],          // indexed by representative
    bad: [u8; 512],
    bucket: [Bits; 3],        // physical points with raw 0,1,2
    ex: i32,
    tabu: [u32; 512],
}
```

Define

\[
X=\sum_\ell(c_\ell-2)_+,\qquad
r(p)=\sum_{\ell\ni p}[c_\ell\ge2],\qquad
b(p)=\sum_{\ell\ni p}[c_\ell\ge3].
\]

Maintain these for occupied points too. Then

```text
F  = bucket[0] & !occ
N1 = bucket[1] & !occ
N2 = bucket[2] & !occ
```

### Exact pair update

A pair operation needs only the lines through its representative \(p\). The mate updates the corresponding mirrored lines.

```text
change_pair(p, s):                    // s = +1 or -1
    for l in incident[p]:
        m = mirror_line[l]
        shared = (l == m)
        old = cnt[l]
        new = old + s * (1 + shared)

        cnt[l] = cnt[m] = new
        ex += (2 - shared) * (pos(new-2) - pos(old-2))

        dr = [new>=2] - [old>=2]
        db = [new>=3] - [old>=3]

        if dr != 0 or db != 0:
            for q in impact[l]:
                w = 1 + [mate[q]==q && !shared]
                bad[q] += w*db

                if dr != 0:
                    update_bucket(q, raw[q], raw[q]+w*dr)
                    raw[q] += w*dr

    toggle occupancy of p and mate[p]
```

`impact[l]` deduplicates representatives. `update_bucket` changes the bits for both physical members, or once for a fixed point. Skip bucket writes when both costs exceed two.

The factor \(w=2\) handles a fixed-plane point incident to two distinct mirrored lines.

This gives roughly **126 line visits per swap** on average, plus threshold-crossing work. The known 92-core averages 57.7 incident lines per selected representative. Expect a few hundred primitive operations, with no global point rescan.

### Exact constant-time swap evaluation

This is the most important hot-loop optimization.

For a paired-only core, even an invalid one,

\[
\operatorname{add}(j)=2r(j),\qquad
\operatorname{removeGain}(i)=2b(i).
\]

The shared mate line is invariant and has even occupancy, making both formulas exact.

For removing pair \(i\) and inserting pair \(j\), let

\[
D=\{\operatorname{line}(i,j),
     \operatorname{line}(g(i),j)\}\setminus\{0\}
\]

with duplicates removed. Define

\[
h(i,j)=\sum_{\ell\in D}
[c_\ell\ge2\ \land\ c_\ell-1-[g\ell=\ell]<2].
\]

Then

\[
\boxed{X'=X+2\bigl(r(j)-b(i)-h(i,j)\bigr).}
\]

Only two line lookups are needed. No speculative state mutation.

**I tested this formula on 5,000 random swaps across all five involutions**, including invalid cores and `Cs_diag`. All predicted excess changes matched, and periodic full recounts confirmed the incremental counts.

Two consequences:

- Paired-core excess is always even. Use \(X/2\) as the conflict objective.
- From a valid core, a valid single-pair replacement necessarily has \(r(j)\le2\).

## 2. Exact completion oracle

### Symmetry shortcut

For any free nonfixed \(u\), its mate is free. Furthermore, the invariant line through \(u,g(u)\) has even core occupancy, necessarily zero.

Thus **every free nonfixed orbit is an immediately insertable pair**.

For the four fixed-point-free involutions:

- A compatible triple containing a complete pair extends automatically to 96.
- A genuinely asymmetric triple requires three distinct free orbits, hence \(|F|\ge6\).
- Two distinct free orbits can have zero, two or four cross-edges.

For `Cs_diag`, a fixed third point has no distinct mate. Retain the general completion check.

### Build the graph

For small \(F\), extract its points into `v[]` and use local `u64` adjacency masks.

```text
for i < j:
    l = line_of[v[i]][v[j]]
    if cnt[l] == 0:
        adj[i] |= bit(j)
        adj[j] |= bit(i)
```

Precompute local masks `col[i][j]` containing all free vertices on their common physical line. A zero line produces an empty mask.

### Exact maximum compatible subset

Ordinary maximum clique overestimates the answer. Use clique DFS with dynamic collinearity exclusions.

```text
dfs(chosen, P):
    update best from chosen
    if best >= target: return SUCCESS

    while P != 0:
        if len(chosen) + popcount(P) <= best: return

        u = pop_lsb(P)
        Q = P & adj[u]

        for a in chosen:
            Q &= !col[a][u]

        dfs(chosen + [u], Q)
```

Every time a vertex is added, exclude all future points collinear with any newly selected pair.

Use targets 4 and 6 for the 92- and 90-cores respectively, recording a witness immediately at 3 and 5. Remove the target cutoff for a full maximum calculation.

For the common 92-core case, specialize the first three levels:

```text
for each edge (a,b), a<b:
    C = adj[a] & adj[b] & higher(b) & !col[a][b]
    for c in C:
        report95(a,b,c)
        D = C & adj[c] & higher(c)
        D &= !col[a][c] & !col[b][c]
        if D != 0: report96(a,b,c,lsb(D))
```

Use physical `[u64;8]` masks as a fallback if \(|F|>64\).

For typical \(F=0\ldots 8\), the entire graph and DFS are tiny. Microsecond-scale evaluation is a reasonable target, pending benchmarking.

## 3. Guided objective

Use two regimes. Reach feasibility through pair-space breakout Tabu, then optimize completion potential while retaining feasibility whenever possible.

For valid cores compute:

| Symbol | Meaning |
|---|---|
| \(M\) | Maximum compatible addition size, capped at target |
| \(f\) | \(|F|\) |
| \(e\) | Number of free graph edges |
| \(e_\times\) | Edges between distinct orbits |
| \(w\) | One-conflict triangle completion opportunities |
| \(n_1,n_2\) | Near-free point counts |

For each free edge \(a,b\), consider \(c\in(F\cup N_1)\setminus\{a,b\}\). Its exact insertion cost after adding that edge is

\[
d(c\mid a,b)=r(c)
+[c_{\ell(a,c)}=1]
+[c_{\ell(b,c)}=1]
+[\operatorname{collinear}(a,b,c)].
\]

Count \(d=1\) completions, preferably involving three different orbits, toward \(w\).

A concrete starting score, maximized:

\[
\boxed{
Q=256M+24f+8e+12e_\times+
6\min(w,32)+4n_1+n_2-P_{\rm basin}.
}
\]

The cross-orbit and near-triangle terms reward useful asymmetric structure. \(n_2\) supplies a gradient when \(F=N_1=\varnothing\).

These weights are suggested experimental settings.

## 4. Move engine

### Phase A — Reach a valid paired core

Start with randomized greedy pair insertion to exactly 46 or 45 pairs.

```text
while ex > 0:
    sample 3 selected pairs i with bad[i] > 0

    for each i:
        scan all unselected pair representatives j
        compute X' by constant-time formula
        retain best admissible candidates

    execute minimum-X' move, random tie break
    forbid reinserting removed pair for 5..11 iterations

    if no improvement for 128 iterations:
        kick 3..6 pairs and greedily refill

    if no improvement for 2048 iterations:
        restart
```

Permit tabu aspiration for a new best excess or newly feasible core.

For cold searches, allow unrestricted excess until feasibility is reached.

### Phase B — Walk valid cores

Efficiently enumerate all possible valid outgoing moves:

1. For a free incoming pair \(j\), any outgoing pair is legal.
2. For \(r(j)=1\) or 2, inspect its first saturated line. Its two occupants give at most two possible outgoing pair IDs.
3. Filter these candidates using the exact swap formula.
4. Ignore \(r(j)>2\).

```text
check completion oracle on current core

moves = legal_swaps()
sample up to 12 moves, favoring previously unseen cores

for (i,j) in sample:
    remove(i)
    probe 90-core if scheduled
    add(j)
    evaluate Q and completion
    undo

execute highest-Q admissible move
```

Accept the best move even if it worsens \(Q\). Tabu tenure `7..15`, with a recent-state hash ring of 256 entries.

When legal moves are exhausted or \(Q\) stagnates for 24 steps, initiate a barrier crossing.

### Barrier crossing

Work in pair-excess units \(x=X/2\).

- Prefer \(x=1\) for the first 32 repair moves.
- Allow \(x\le2\) for another 64 moves.
- Restore the best valid snapshot if repair fails.

Select incoming candidates that maximize near-free counts after the move. During repair, prioritize lower excess lexicographically, then completion potential.

### Exact targeted two-pair swap

For an incoming pair \(j\) with \(1\le r(j)\le4\), collect its saturated lines. Each gives a blocker clause containing the orbit IDs of its two selected occupants.

```text
cover(blockers, removed):
    if all blockers hit:
        remove these one or two pairs
        insert j
        find a free nonfixed refill pair k if needed
        evaluate resulting core
        undo
    else if len(removed) < 2:
        choose first unhit blocker {a,b}
        recurse with a
        recurse with b
```

At most four leaf branches for a two-pair cover. A removed orbit can unblock at most two distinct lines through \(j\), explaining the \(r(j)\le4\) cutoff.

Try 12–24 such incoming orbits per stagnation event before a larger kick.

## 5. Use 45 pairs + 5 as the repair engine

**Yes, include it.** It subsumes the proposed single-point ejection repair.

Given a 92-core \(S\), remove a pair \(i\), obtaining \(T=S\setminus i\). Solve the exact five-addition problem on \(F(T)\).

This single oracle covers:

- Any successful 46-pair swap followed by three additions.
- Any 94-point completion followed by ejecting one core point and repairing to 95.
- Any ejection of a complete core pair followed by unrestricted refill.
- Genuine five-unmatched solutions.

The surviving mate of an ejected point is simply one of the five additions.

For fixed-point-free \(g\), a genuinely five-unmatched solution needs \(|F(T)|\ge10\). Still check smaller free sets whenever \(|F(T)|\ge5\), since they can recover 46-pair solutions.

Suggested scheduling:

```text
Every valid 92-core:
    exact 3/4-addition oracle

Every fourth valid core:
    probe 4 promising pair removals

Every stagnation or new elite:
    probe all 46 pair removals
    exact 5/6-addition oracle on each
```

Reuse the modified state during swap evaluation. Avoid redundant full probes with a small hash cache.

## 6. Basin exclusion and diversity

### Stronger exact cut verified on your three witnesses

Let \(A\) be one of:

- The 96-point union \(U=S_{\rm ours}\cup gS_{\rm ours}\).
- The c08 witness.
- The c11 witness.

I independently enumerated blocker-cover unions through six deletions. The maximum numbers of individually unlocked outsiders were:

| Deletions | Our 90-point base, outside \(U\) | c08 | c11 |
|---:|---:|---:|---:|
| 1 | 0 | 0 | 0 |
| 2 | 1 | 0 | 2 |
| 3 | 2 | 1 | 3 |
| 4 | 4 | 2 | 4 |
| 5 | 5 | 2 | 6 |
| 6 | 6 | 3 | 7 |

For c11, the two exceptional five-deletion covers and four exceptional six-deletion covers all fail mutual compatibility. I cross-checked these using independently generated blocker pairs.

For our union, the six special triple points contribute at most four selections.

Consequently, every valid 95 satisfies

\[
\boxed{|S_{95}\setminus A|\ge8}
\qquad\Longleftrightarrow\qquad
\boxed{|S_{95}\cap A|\le87}.
\]

Apply this to every cube image. There are only **48 distinct masks total**, comprising 24 for \(U\), 12 for c08 and 12 for c11.

### Implementation

```text
overlap = max_A popcount(core & A)

if overlap >= 88:
    skip direct completion search
```

The stronger completion feasibility check for each mask is

\[
|S\setminus A|+\min(95-|S|,\ |F\setminus A|)\ge8.
\]

Still permit traversal through excluded cores during repair.

For heuristic diversity use

\[
P_{\rm basin}=40\max(0,\mathrm{overlap}-76)^2.
\]

Compute overlaps only for valid candidates or elites.

### Restart distribution

| Fraction | Initialization |
|---:|---|
| 50% | Fresh randomized greedy construction |
| 25% | Destroy 10–18 pairs of a diverse elite, refill |
| 15% | Destroy 12–20 pairs of an aligned published seed |
| 10% | Destroy 18–26 pairs and perform a high-noise refill |

I checked the best aligned pair counts:

| Seed | `C2_diag` | `C2_z` | `Ci` | `Cs_diag` |
|---|---:|---:|---:|---:|
| Ours | 46 | 15 | 12 | 10 |
| c08 | 47 | 10 | 47 | 42 |
| c11 | 12 | 47 | 0 | 43 |

For c08 under `C2_diag`, transform coordinates to \((x,7-z,y)\). c11 already has the desired `C2_z` orientation.

Retain 16 elites per worker. Require at least 12 changed points after best cube alignment for a new elite, unless it improves the existing representative's score.

## 7. Exact three-worker allocation

Run ten independent 120-second epochs, preserving elites between epochs.

| Worker | Schedule per 120-second epoch |
|---|---|
| 0 | 90 s `C2_diag` 46+3, 30 s `C2_diag` 45+5 |
| 1 | 90 s `C2_z` 46+3, 30 s `C2_z` 45+5 |
| 2 | 50 s `Ci` 46+3, 15 s `Ci` 45+5, 40 s `Cs_diag` 45+5, 15 s `Cs_axis` 46+3 |

All 46+3 modes include the opportunistic 45+5 probes.

This allocates 3,600 CPU-seconds:

| Involution | CPU-seconds |
|---|---:|
| `C2_diag` | 1,200 |
| `C2_z` | 1,200 |
| `Ci` | 650 |
| `Cs_diag` | 400 |
| `Cs_axis` | 150 |

The allocation prioritizes the two previously productive involutions while reserving a third worker for genuinely different geometry.

## 8. Rust implementation budget

| Component | Approximate lines |
|---|---:|
| Geometry and symmetry preprocessing | 115 |
| Bitsets, RNG, state updates | 115 |
| Completion DFS and scoring | 95 |
| Tabu and barrier search | 135 |
| Two-pair covers, kicks, restarts | 90 |
| Seeds, diversity, threading, verification | 110 |
| **Total** | **660** |

Use `std::thread::scope`, immutable shared geometry, thread-local states, SplitMix64-seeded RNGs, and an `AtomicBool` for termination. Compile with `-C opt-level=3 -C target-cpu=native -C lto=fat`.

Before reporting success, independently verify all triples with integer cross products — 138,415 for 95 and 142,880 for 96.

**My strongest recommendation:** implement the constant-time swap delta, the exact drop-one-pair five-addition oracle, and the 48-mask basin exclusion together. These directly address the computational bottleneck, the missing asymmetric move family, and the observed convergence back to known witnesses.

The geometry, swap identities and exclusion cuts were checked read-only. The search weights, timing estimates and worker allocation remain experimental. No files were written.