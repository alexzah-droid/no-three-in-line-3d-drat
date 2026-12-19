use std::collections::{HashSet, VecDeque};
use std::env;
use std::fs::{self, File};
use std::io::Write;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

type P = u16;
type L = u16;
type Bits = [u64; 8];

const ZERO_BITS: Bits = [0u64; 8];

#[inline]
fn set_bit(b: &mut Bits, p: P) {
    let idx = (p as usize) >> 6;
    b[idx] |= 1u64 << ((p as usize) & 63);
}

#[inline]
fn clear_bit(b: &mut Bits, p: P) {
    let idx = (p as usize) >> 6;
    b[idx] &= !(1u64 << ((p as usize) & 63));
}

#[inline]
fn toggle_bit(b: &mut Bits, p: P) {
    let idx = (p as usize) >> 6;
    b[idx] ^= 1u64 << ((p as usize) & 63);
}

#[inline]
fn get_bit(b: &Bits, p: P) -> bool {
    let idx = (p as usize) >> 6;
    (b[idx] >> ((p as usize) & 63)) & 1 != 0
}

#[inline]
fn and_not(a: &Bits, b: &Bits) -> Bits {
    [
        a[0] & !b[0],
        a[1] & !b[1],
        a[2] & !b[2],
        a[3] & !b[3],
        a[4] & !b[4],
        a[5] & !b[5],
        a[6] & !b[6],
        a[7] & !b[7],
    ]
}

#[inline]
fn popcount_bits(b: &Bits) -> u32 {
    b[0].count_ones()
        + b[1].count_ones()
        + b[2].count_ones()
        + b[3].count_ones()
        + b[4].count_ones()
        + b[5].count_ones()
        + b[6].count_ones()
        + b[7].count_ones()
}

#[inline]
fn popcount_and(a: &Bits, b: &Bits) -> u32 {
    (a[0] & b[0]).count_ones()
        + (a[1] & b[1]).count_ones()
        + (a[2] & b[2]).count_ones()
        + (a[3] & b[3]).count_ones()
        + (a[4] & b[4]).count_ones()
        + (a[5] & b[5]).count_ones()
        + (a[6] & b[6]).count_ones()
        + (a[7] & b[7]).count_ones()
}

#[inline]
fn extract_bits(b: &Bits, out: &mut Vec<P>) {
    out.clear();
    for (w_idx, &word) in b.iter().enumerate() {
        let mut w = word;
        let base = (w_idx * 64) as P;
        while w != 0 {
            let tz = w.trailing_zeros() as P;
            out.push(base + tz);
            w &= w - 1;
        }
    }
}

#[inline]
fn hash_bits(b: &Bits) -> u64 {
    let mut h = 0x9e3779b97f4a7c15u64;
    for &w in b {
        h ^= w.wrapping_mul(0xbf58476d1ce4e5b9);
        h = h.rotate_left(27).wrapping_mul(0x94d049bb133111eb);
    }
    h ^ (h >> 31)
}

struct Rng(u64);
impl Rng {
    fn new(seed: u64) -> Self {
        let mut r = Self(seed);
        r.next_u64();
        r
    }
    #[inline]
    fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e3779b97f4a7c15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
        z ^ (z >> 31)
    }
    #[inline]
    fn gen_range(&mut self, n: usize) -> usize {
        if n <= 1 {
            return 0;
        }
        (self.next_u64() as usize) % n
    }
    #[inline]
    fn gen_f64(&mut self) -> f64 {
        ((self.next_u64() >> 11) as f64) * (1.0 / ((1u64 << 53) as f64))
    }
}

fn gcd(mut a: i32, mut b: i32) -> i32 {
    a = a.abs();
    b = b.abs();
    while b != 0 {
        let t = a % b;
        a = b;
        b = t;
    }
    a
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Involution {
    C2Diag,
    C2Z,
    Ci,
    CsDiag,
    CsAxis,
}

impl Involution {
    fn name(&self) -> &'static str {
        match self {
            Involution::C2Diag => "C2_diag",
            Involution::C2Z => "C2_z",
            Involution::Ci => "Ci",
            Involution::CsDiag => "Cs_diag",
            Involution::CsAxis => "Cs_axis",
        }
    }
    fn apply(&self, m: i32, x: i32, y: i32, z: i32) -> (i32, i32, i32) {
        let k = m - 1;
        match self {
            Involution::C2Diag => (y, x, k - z),
            Involution::C2Z => (k - x, k - y, z),
            Involution::Ci => (k - x, k - y, k - z),
            Involution::CsDiag => (y, x, z),
            Involution::CsAxis => (x, y, k - z),
        }
    }
}

struct Grid {
    m: usize,
    n_pts: usize,
    coords: Vec<(i32, i32, i32)>,
    line_of: Vec<L>,         // n_pts * n_pts, 0 = no tracked line
    lines: Vec<[P; 8]>,      // index 0 is dummy empty line
    len: Vec<u8>,            // len[0] = 0
    start: Vec<u32>,         // CSR start, length n_pts + 1
    incident: Vec<L>,        // CSR incident lines
    line_mask: Vec<Bits>,    // bitmask of points on each line
    oh_perms: Vec<Vec<P>>,   // 48 O_h permutations of points
}

impl Grid {
    fn new(m: usize) -> Self {
        let n_pts = m * m * m;
        let mi = m as i32;
        let mut coords = Vec::with_capacity(n_pts);
        for x in 0..mi {
            for y in 0..mi {
                for z in 0..mi {
                    coords.push((x, y, z));
                }
            }
        }
        let idx = |x: i32, y: i32, z: i32| -> P {
            ((x as usize) * m * m + (y as usize) * m + (z as usize)) as P
        };

        let mut dirs = Vec::new();
        for dx in -(mi - 1)..=(mi - 1) {
            for dy in -(mi - 1)..=(mi - 1) {
                for dz in -(mi - 1)..=(mi - 1) {
                    if dx == 0 && dy == 0 && dz == 0 {
                        continue;
                    }
                    if dx < 0 || (dx == 0 && dy < 0) || (dx == 0 && dy == 0 && dz < 0) {
                        continue;
                    }
                    if gcd(gcd(dx, dy), dz) == 1 {
                        dirs.push((dx, dy, dz));
                    }
                }
            }
        }

        let mut lines = vec![[0u16; 8]];
        let mut len = vec![0u8];
        let mut line_mask = vec![ZERO_BITS];
        let mut line_of = vec![0u16; n_pts * n_pts];
        let mut pt_lines_tmp: Vec<Vec<L>> = vec![Vec::new(); n_pts];

        for &(dx, dy, dz) in &dirs {
            for x in 0..mi {
                for y in 0..mi {
                    for z in 0..mi {
                        let (px, py, pz) = (x - dx, y - dy, z - dz);
                        if px >= 0 && px < mi && py >= 0 && py < mi && pz >= 0 && pz < mi {
                            continue;
                        }
                        let mut pts = [0u16; 8];
                        let mut l_len = 0usize;
                        let (mut cx, mut cy, mut cz) = (x, y, z);
                        while cx >= 0 && cx < mi && cy >= 0 && cy < mi && cz >= 0 && cz < mi {
                            pts[l_len] = idx(cx, cy, cz);
                            l_len += 1;
                            cx += dx;
                            cy += dy;
                            cz += dz;
                        }
                        if l_len >= 3 {
                            let li = lines.len() as L;
                            let mut mask = ZERO_BITS;
                            for i in 0..l_len {
                                let p = pts[i];
                                set_bit(&mut mask, p);
                                pt_lines_tmp[p as usize].push(li);
                                for j in (i + 1)..l_len {
                                    let q = pts[j];
                                    line_of[(p as usize) * n_pts + (q as usize)] = li;
                                    line_of[(q as usize) * n_pts + (p as usize)] = li;
                                }
                            }
                            lines.push(pts);
                            len.push(l_len as u8);
                            line_mask.push(mask);
                        }
                    }
                }
            }
        }

        let mut start = Vec::with_capacity(n_pts + 1);
        let mut incident = Vec::new();
        for p in 0..n_pts {
            start.push(incident.len() as u32);
            incident.extend_from_slice(&pt_lines_tmp[p]);
        }
        start.push(incident.len() as u32);

        // 48 O_h symmetries
        let perms6 = [
            [0, 1, 2],
            [0, 2, 1],
            [1, 0, 2],
            [1, 2, 0],
            [2, 0, 1],
            [2, 1, 0],
        ];
        let mut oh_perms = Vec::with_capacity(48);
        for perm in &perms6 {
            for signs in 0..8 {
                let mut map = vec![0u16; n_pts];
                for p in 0..n_pts {
                    let c = [coords[p].0, coords[p].1, coords[p].2];
                    let mut nc = [0i32; 3];
                    for axis in 0..3 {
                        let v = c[perm[axis]];
                        nc[axis] = if (signs >> axis) & 1 != 0 { mi - 1 - v } else { v };
                    }
                    map[p] = idx(nc[0], nc[1], nc[2]);
                }
                oh_perms.push(map);
            }
        }

        Self {
            m,
            n_pts,
            coords,
            line_of,
            lines,
            len,
            start,
            incident,
            line_mask,
            oh_perms,
        }
    }

    #[inline]
    fn line(&self, a: P, b: P) -> L {
        self.line_of[(a as usize) * self.n_pts + (b as usize)]
    }

    #[inline]
    fn inc(&self, p: P) -> &[L] {
        let s = self.start[p as usize] as usize;
        let e = self.start[p as usize + 1] as usize;
        &self.incident[s..e]
    }

    fn transform_bits(&self, bits: &Bits, oh_idx: usize) -> Bits {
        let map = &self.oh_perms[oh_idx];
        let mut out = ZERO_BITS;
        for p in 0..self.n_pts {
            if get_bit(bits, p as P) {
                set_bit(&mut out, map[p]);
            }
        }
        out
    }
}

struct Sym {
    inv: Involution,
    mate: Vec<P>,
    rep: Vec<P>,
    pairs: Vec<P>,          // representatives p < mate[p]
    mirror_line: Vec<L>,
    impact: Vec<[P; 8]>,    // unique orbit representatives per line
    impact_len: Vec<u8>,
}

impl Sym {
    fn new(g: &Grid, inv: Involution) -> Self {
        let n = g.n_pts;
        let mi = g.m as i32;
        let mut mate = vec![0u16; n];
        let mut rep = vec![0u16; n];
        let mut pairs = Vec::new();
        for p in 0..n {
            let (x, y, z) = g.coords[p];
            let (nx, ny, nz) = inv.apply(mi, x, y, z);
            let mp = ((nx as usize) * g.m * g.m + (ny as usize) * g.m + (nz as usize)) as P;
            mate[p] = mp;
            rep[p] = (p as P).min(mp);
            if (p as P) < mp {
                pairs.push(p as P);
            }
        }

        let n_lines = g.lines.len();
        let mut mirror_line = vec![0u16; n_lines];
        let mut impact = vec![[0u16; 8]; n_lines];
        let mut impact_len = vec![0u8; n_lines];

        for li in 1..n_lines {
            let l_len = g.len[li] as usize;
            let a = g.lines[li][0];
            let b = g.lines[li][1];
            let ma = mate[a as usize];
            let mb = mate[b as usize];
            mirror_line[li] = g.line(ma, mb);

            let mut imp = [0u16; 8];
            let mut ilen = 0usize;
            for k in 0..l_len {
                let r = rep[g.lines[li][k] as usize];
                let mut seen = false;
                for j in 0..ilen {
                    if imp[j] == r {
                        seen = true;
                        break;
                    }
                }
                if !seen {
                    imp[ilen] = r;
                    ilen += 1;
                }
            }
            impact[li] = imp;
            impact_len[li] = ilen as u8;
        }

        Self {
            inv,
            mate,
            rep,
            pairs,
            mirror_line,
            impact,
            impact_len,
        }
    }
}

#[derive(Clone)]
struct State {
    occ: Bits,
    selected: Vec<P>,
    in_sel: Vec<bool>, // indexed by point (true for selected representatives)
    cnt: Vec<u8>,
    raw: Vec<u8>,      // indexed by representative
    bad: Vec<u8>,      // indexed by representative
    bucket: [Bits; 3], // physical points with raw == 0, 1, 2
    ex: i32,
}

impl State {
    fn new(g: &Grid, _sym: &Sym) -> Self {
        let n = g.n_pts;
        let mut b0 = ZERO_BITS;
        for p in 0..n {
            set_bit(&mut b0, p as P);
        }
        Self {
            occ: ZERO_BITS,
            selected: Vec::with_capacity(64),
            in_sel: vec![false; n],
            cnt: vec![0u8; g.lines.len()],
            raw: vec![0u8; n],
            bad: vec![0u8; n],
            bucket: [b0, ZERO_BITS, ZERO_BITS],
            ex: 0,
        }
    }

    fn reset(&mut self, g: &Grid) {
        self.occ = ZERO_BITS;
        self.selected.clear();
        self.in_sel.fill(false);
        self.cnt.fill(0);
        self.raw.fill(0);
        self.bad.fill(0);
        let mut b0 = ZERO_BITS;
        for p in 0..g.n_pts {
            set_bit(&mut b0, p as P);
        }
        self.bucket = [b0, ZERO_BITS, ZERO_BITS];
        self.ex = 0;
    }

    #[inline]
    fn update_bucket(&mut self, sym: &Sym, q: P, old_r: u8, new_r: u8) {
        if old_r == new_r {
            return;
        }
        let mq = sym.mate[q as usize];
        if old_r < 3 {
            let b = &mut self.bucket[old_r as usize];
            clear_bit(b, q);
            if mq != q {
                clear_bit(b, mq);
            }
        }
        if new_r < 3 {
            let b = &mut self.bucket[new_r as usize];
            set_bit(b, q);
            if mq != q {
                set_bit(b, mq);
            }
        }
    }

    #[inline]
    fn change_pair(&mut self, g: &Grid, sym: &Sym, p: P, s: i32) {
        let mp = sym.mate[p as usize];
        debug_assert!(p < mp);
        for &li in g.inc(p) {
            let l = li as usize;
            let m = sym.mirror_line[l] as usize;
            let shared = l == m;
            let old = self.cnt[l] as i32;
            let new = old + s * (1 + shared as i32);
            self.cnt[l] = new as u8;
            self.cnt[m] = new as u8;

            let old_pos = if old > 2 { old - 2 } else { 0 };
            let new_pos = if new > 2 { new - 2 } else { 0 };
            self.ex += (2 - shared as i32) * (new_pos - old_pos);

            let dr = (new >= 2) as i32 - (old >= 2) as i32;
            let db = (new >= 3) as i32 - (old >= 3) as i32;
            if dr != 0 || db != 0 {
                let ilen = sym.impact_len[l] as usize;
                let imp = &sym.impact[l];
                for k in 0..ilen {
                    let q = imp[k];
                    let w = 1 + ((sym.mate[q as usize] == q) && !shared) as i32;
                    if db != 0 {
                        self.bad[q as usize] = (self.bad[q as usize] as i32 + w * db) as u8;
                    }
                    if dr != 0 {
                        let old_r = self.raw[q as usize];
                        let new_r = (old_r as i32 + w * dr) as u8;
                        self.update_bucket(sym, q, old_r, new_r);
                        self.raw[q as usize] = new_r;
                    }
                }
            }
        }
        toggle_bit(&mut self.occ, p);
        toggle_bit(&mut self.occ, mp);
    }

    #[inline]
    fn add_pair(&mut self, g: &Grid, sym: &Sym, p: P) {
        debug_assert!(!self.in_sel[p as usize]);
        self.change_pair(g, sym, p, 1);
        self.in_sel[p as usize] = true;
        self.selected.push(p);
    }

    #[inline]
    fn remove_pair_at(&mut self, g: &Grid, sym: &Sym, idx: usize) -> P {
        let p = self.selected.swap_remove(idx);
        debug_assert!(self.in_sel[p as usize]);
        self.in_sel[p as usize] = false;
        self.change_pair(g, sym, p, -1);
        p
    }

    #[inline]
    fn remove_pair(&mut self, g: &Grid, sym: &Sym, p: P) {
        let idx = self.selected.iter().position(|&x| x == p).unwrap();
        self.remove_pair_at(g, sym, idx);
    }

    #[inline]
    fn swap_excess(&self, g: &Grid, sym: &Sym, rem_i: P, add_j: P) -> i32 {
        let l1 = g.line(rem_i, add_j);
        let l2 = g.line(sym.mate[rem_i as usize], add_j);
        let mut h = 0i32;
        if l1 != 0 {
            let l = l1 as usize;
            let c = self.cnt[l] as i32;
            let shared = (sym.mirror_line[l] as usize == l) as i32;
            if c >= 2 && c - 1 - shared < 2 {
                h += 1;
            }
        }
        if l2 != 0 && l2 != l1 {
            let l = l2 as usize;
            let c = self.cnt[l] as i32;
            let shared = (sym.mirror_line[l] as usize == l) as i32;
            if c >= 2 && c - 1 - shared < 2 {
                h += 1;
            }
        }
        self.ex + 2 * (self.raw[add_j as usize] as i32 - self.bad[rem_i as usize] as i32 - h)
    }

    #[inline]
    fn free_bits(&self) -> Bits {
        and_not(&self.bucket[0], &self.occ)
    }

    #[inline]
    fn n1_bits(&self) -> Bits {
        and_not(&self.bucket[1], &self.occ)
    }

    #[inline]
    fn n2_bits(&self) -> Bits {
        and_not(&self.bucket[2], &self.occ)
    }
}

struct CompletionResult {
    max_k: usize,
    best_pts: Vec<P>,
    f_count: usize,
    edges: usize,
    cross_edges: usize,
    near_tri: usize,
}

fn solve_completion(
    g: &Grid,
    sym: &Sym,
    st: &State,
    target: usize,
    compute_near_tri: bool,
) -> CompletionResult {
    let f_bits = st.free_bits();
    let mut v = Vec::with_capacity(32);
    extract_bits(&f_bits, &mut v);
    let f_count = v.len();

    if f_count == 0 {
        return CompletionResult {
            max_k: 0,
            best_pts: Vec::new(),
            f_count: 0,
            edges: 0,
            cross_edges: 0,
            near_tri: 0,
        };
    }

    if f_count == 1 {
        return CompletionResult {
            max_k: 1,
            best_pts: vec![v[0]],
            f_count: 1,
            edges: 0,
            cross_edges: 0,
            near_tri: 0,
        };
    }

    // Fast path for |F| <= 64 (almost always true on 90/92-cores)
    if f_count <= 64 {
        let mut adj = [0u64; 64];
        let mut edges = 0usize;
        let mut cross_edges = 0usize;

        for i in 0..f_count {
            let vi = v[i];
            let ri = sym.rep[vi as usize];
            for j in (i + 1)..f_count {
                let vj = v[j];
                let l = g.line(vi, vj) as usize;
                if st.cnt[l] == 0 {
                    adj[i] |= 1u64 << j;
                    adj[j] |= 1u64 << i;
                    edges += 1;
                    if ri != sym.rep[vj as usize] {
                        cross_edges += 1;
                    }
                }
            }
        }

        // Precompute local collinearity masks only when needed
        let mut col = vec![0u64; f_count * f_count];
        for i in 0..f_count {
            let vi = v[i];
            for j in (i + 1)..f_count {
                let vj = v[j];
                let l = g.line(vi, vj) as usize;
                if l != 0 {
                    let lmask = &g.line_mask[l];
                    let mut cm = 0u64;
                    for k in 0..f_count {
                        if get_bit(lmask, v[k]) {
                            cm |= 1u64 << k;
                        }
                    }
                    col[i * f_count + j] = cm;
                    col[j * f_count + i] = cm;
                }
            }
        }

        let mut best_k = 1usize;
        let mut best_idx = vec![0usize];

        // Specialized fast check for target <= 4 (92-core)
        if target <= 4 {
            'outer4: for a in 0..f_count {
                let mut nb = adj[a] & (!0u64 << (a + 1));
                while nb != 0 {
                    let b = nb.trailing_zeros() as usize;
                    nb &= nb - 1;
                    if best_k < 2 {
                        best_k = 2;
                        best_idx.clear();
                        best_idx.push(a);
                        best_idx.push(b);
                    }
                    let mut c_mask = adj[a] & adj[b] & (!0u64 << (b + 1)) & !col[a * f_count + b];
                    while c_mask != 0 {
                        let c = c_mask.trailing_zeros() as usize;
                        c_mask &= c_mask - 1;
                        if best_k < 3 {
                            best_k = 3;
                            best_idx.clear();
                            best_idx.push(a);
                            best_idx.push(b);
                            best_idx.push(c);
                            if target <= 3 {
                                break 'outer4;
                            }
                        }
                        if target >= 4 {
                            let d_mask = c_mask
                                & adj[c]
                                & !col[a * f_count + c]
                                & !col[b * f_count + c];
                            if d_mask != 0 {
                                let d = d_mask.trailing_zeros() as usize;
                                best_k = 4;
                                best_idx.clear();
                                best_idx.push(a);
                                best_idx.push(b);
                                best_idx.push(c);
                                best_idx.push(d);
                                break 'outer4;
                            }
                        }
                    }
                }
            }
        } else {
            // General exact DFS with dynamic collinearity exclusion
            struct DfsCtx<'a> {
                n: usize,
                adj: &'a [u64; 64],
                col: &'a [u64],
                target: usize,
                best_k: usize,
                best_idx: Vec<usize>,
                chosen: Vec<usize>,
            }
            impl<'a> DfsCtx<'a> {
                fn run(&mut self, mut cand: u64) {
                    let cur = self.chosen.len();
                    if cur > self.best_k {
                        self.best_k = cur;
                        self.best_idx.clear();
                        self.best_idx.extend_from_slice(&self.chosen);
                        if self.best_k >= self.target {
                            return;
                        }
                    }
                    while cand != 0 {
                        if cur + (cand.count_ones() as usize) <= self.best_k {
                            return;
                        }
                        let u = cand.trailing_zeros() as usize;
                        cand &= cand - 1;
                        let mut next_cand = cand & self.adj[u];
                        for &a in &self.chosen {
                            next_cand &= !self.col[a * self.n + u];
                        }
                        self.chosen.push(u);
                        self.run(next_cand);
                        self.chosen.pop();
                        if self.best_k >= self.target {
                            return;
                        }
                    }
                }
            }
            let init_cand = if f_count == 64 { !0u64 } else { (1u64 << f_count) - 1 };
            let mut ctx = DfsCtx {
                n: f_count,
                adj: &adj,
                col: &col,
                target,
                best_k: 0,
                best_idx: Vec::new(),
                chosen: Vec::with_capacity(target),
            };
            ctx.run(init_cand);
            best_k = ctx.best_k;
            best_idx = ctx.best_idx;
        }

        // Compute one-conflict triangle completion opportunities w
        let mut near_tri = 0usize;
        if compute_near_tri && edges > 0 && best_k < target {
            let n1_bits = st.n1_bits();
            let mut cands = Vec::with_capacity(f_count + 32);
            cands.extend_from_slice(&v);
            let mut n1_vec = Vec::with_capacity(32);
            extract_bits(&n1_bits, &mut n1_vec);
            cands.extend_from_slice(&n1_vec);

            'w_loop: for a in 0..f_count {
                let va = v[a];
                let ra = sym.rep[va as usize];
                let mut nb = adj[a] & (!0u64 << (a + 1));
                while nb != 0 {
                    let b = nb.trailing_zeros() as usize;
                    nb &= nb - 1;
                    let vb = v[b];
                    let rb = sym.rep[vb as usize];
                    let lab = g.line(va, vb);
                    for &vc in &cands {
                        if vc == va || vc == vb {
                            continue;
                        }
                        let rc = sym.rep[vc as usize];
                        let mut d = st.raw[rc as usize] as usize;
                        if d > 1 {
                            continue;
                        }
                        let lac = g.line(va, vc);
                        if lac != 0 && st.cnt[lac as usize] == 1 {
                            d += 1;
                            if d > 1 {
                                continue;
                            }
                        }
                        let lbc = g.line(vb, vc);
                        if lbc != 0 && st.cnt[lbc as usize] == 1 {
                            d += 1;
                            if d > 1 {
                                continue;
                            }
                        }
                        if lab != 0 && lab == lac {
                            d += 1;
                            if d > 1 {
                                continue;
                            }
                        }
                        if d == 1 {
                            // Prefer three distinct orbits
                            if ra != rb && ra != rc && rb != rc {
                                near_tri += 1;
                                if near_tri >= 32 {
                                    break 'w_loop;
                                }
                            }
                        }
                    }
                }
            }
        }

        let best_pts = best_idx.into_iter().map(|i| v[i]).collect();
        return CompletionResult {
            max_k: best_k,
            best_pts,
            f_count,
            edges,
            cross_edges,
            near_tri,
        };
    }

    // Fallback for |F| > 64 (rare, mainly small grids or sparse cores)
    let mut edges = 0usize;
    let mut cross_edges = 0usize;
    let mut adj_vec: Vec<Vec<usize>> = vec![Vec::new(); f_count];
    for i in 0..f_count {
        let vi = v[i];
        let ri = sym.rep[vi as usize];
        for j in (i + 1)..f_count {
            let vj = v[j];
            if st.cnt[g.line(vi, vj) as usize] == 0 {
                adj_vec[i].push(j);
                edges += 1;
                if ri != sym.rep[vj as usize] {
                    cross_edges += 1;
                }
            }
        }
    }
    let mut best_idx = vec![0usize];
    let mut chosen = Vec::with_capacity(target);
    fn dfs_large(
        g: &Grid,
        st: &State,
        v: &[P],
        cand: &[usize],
        target: usize,
        chosen: &mut Vec<usize>,
        best: &mut Vec<usize>,
    ) {
        if chosen.len() > best.len() {
            *best = chosen.clone();
            if best.len() >= target {
                return;
            }
        }
        for (pos, &u) in cand.iter().enumerate() {
            if chosen.len() + (cand.len() - pos) <= best.len() {
                return;
            }
            let vu = v[u];
            let mut next_cand = Vec::new();
            for &w in &cand[pos + 1..] {
                let vw = v[w];
                let luw = g.line(vu, vw);
                if st.cnt[luw as usize] != 0 {
                    continue;
                }
                let mut ok = true;
                for &a in chosen.iter() {
                    let va = v[a];
                    let lau = g.line(va, vu);
                    if lau != 0 && lau == luw {
                        ok = false;
                        break;
                    }
                }
                if ok {
                    next_cand.push(w);
                }
            }
            chosen.push(u);
            dfs_large(g, st, v, &next_cand, target, chosen, best);
            chosen.pop();
            if best.len() >= target {
                return;
            }
        }
    }
    let all_idx: Vec<usize> = (0..f_count).collect();
    dfs_large(g, st, &v, &all_idx, target, &mut chosen, &mut best_idx);
    let best_pts: Vec<P> = best_idx.into_iter().map(|i| v[i]).collect();
    CompletionResult {
        max_k: best_pts.len(),
        best_pts,
        f_count,
        edges,
        cross_edges,
        near_tri: 0,
    }
}

fn verify_exact_cross_product(g: &Grid, pts: &[P]) -> bool {
    let n = pts.len();
    for i in 0..n {
        let (x1, y1, z1) = g.coords[pts[i] as usize];
        for j in (i + 1)..n {
            if pts[i] == pts[j] {
                return false;
            }
            let (x2, y2, z2) = g.coords[pts[j] as usize];
            let (dx1, dy1, dz1) = (x2 - x1, y2 - y1, z2 - z1);
            for k in (j + 1)..n {
                let (x3, y3, z3) = g.coords[pts[k] as usize];
                let (dx2, dy2, dz2) = (x3 - x1, y3 - y1, z3 - z1);
                if dy1 * dz2 - dz1 * dy2 == 0
                    && dz1 * dx2 - dx1 * dz2 == 0
                    && dx1 * dy2 - dy1 * dx2 == 0
                {
                    return false;
                }
            }
        }
    }
    true
}

fn save_witness_json(g: &Grid, pts: &[P], path: &str) -> std::io::Result<()> {
    let mut coords: Vec<(i32, i32, i32)> = pts.iter().map(|&p| g.coords[p as usize]).collect();
    coords.sort();
    let mut f = File::create(path)?;
    writeln!(f, "{{")?;
    writeln!(f, "  \"m\": {},", g.m)?;
    writeln!(f, "  \"size\": {},", coords.len())?;
    writeln!(f, "  \"points\": [")?;
    for (i, (x, y, z)) in coords.iter().enumerate() {
        let comma = if i + 1 < coords.len() { "," } else { "" };
        writeln!(f, "    [{}, {}, {}]{}", x, y, z, comma)?;
    }
    writeln!(f, "  ]")?;
    writeln!(f, "}}")?;
    Ok(())
}

fn load_points_json(path: &str, m: usize) -> Option<Bits> {
    let txt = fs::read_to_string(path).ok()?;
    let mut bits = ZERO_BITS;
    let mut nums = Vec::new();
    let mut cur: Option<i32> = None;
    let bytes = txt.as_bytes();
    // Skip until "points"
    let pos = txt.find("\"points\"")?;
    for &b in &bytes[pos..] {
        if b.is_ascii_digit() {
            cur = Some(cur.unwrap_or(0) * 10 + (b - b'0') as i32);
        } else if let Some(v) = cur.take() {
            nums.push(v);
        }
    }
    if let Some(v) = cur {
        nums.push(v);
    }
    if nums.len() % 3 != 0 || nums.is_empty() {
        return None;
    }
    for chunk in nums.chunks_exact(3) {
        let (x, y, z) = (chunk[0] as usize, chunk[1] as usize, chunk[2] as usize);
        if x < m && y < m && z < m {
            set_bit(&mut bits, (x * m * m + y * m + z) as P);
        }
    }
    Some(bits)
}

fn load_points_txt(path: &str, m: usize) -> Option<Bits> {
    let txt = fs::read_to_string(path).ok()?;
    let mut bits = ZERO_BITS;
    let mut cnt = 0;
    for line in txt.lines() {
        let s = line.trim();
        if s.is_empty() || s.starts_with('#') {
            continue;
        }
        let parts: Vec<usize> = s
            .split_whitespace()
            .filter_map(|w| w.parse::<usize>().ok())
            .collect();
        if parts.len() >= 3 && parts[0] < m && parts[1] < m && parts[2] < m {
            set_bit(&mut bits, (parts[0] * m * m + parts[1] * m + parts[2]) as P);
            cnt += 1;
        }
    }
    if cnt > 0 { Some(bits) } else { None }
}

struct BasinData {
    exclusion_masks: Vec<Bits>, // 48 distinct masks for U, c08, c11
    seed_bits: Vec<Bits>,       // raw seeds for alignment
}

impl BasinData {
    fn load(g: &Grid) -> Self {
        let mut exclusion_masks = Vec::new();
        let mut seen: HashSet<Bits> = HashSet::new();
        let mut seed_bits = Vec::new();

        let add_orbit = |base: &Bits, out: &mut Vec<Bits>, seen: &mut HashSet<Bits>| {
            for oh in 0..48 {
                let img = g.transform_bits(base, oh);
                if seen.insert(img) {
                    out.push(img);
                }
            }
        };

        if let Some(ours) = load_points_json("/workspace/no3inline-3d/best_a3_8.json", g.m) {
            seed_bits.push(ours);
            // Form 96-point union U = S_ours U g(S_ours) with g(x,y,z) = (y,x,7-z)
            let sym_d = Sym::new(g, Involution::C2Diag);
            let mut u_bits = ours;
            for p in 0..g.n_pts {
                if get_bit(&ours, p as P) {
                    set_bit(&mut u_bits, sym_d.mate[p]);
                }
            }
            add_orbit(&u_bits, &mut exclusion_masks, &mut seen);
        }
        if let Some(c08) = load_points_txt("/workspace/no3inline-3d/n8_94_c08.txt", g.m) {
            seed_bits.push(c08);
            add_orbit(&c08, &mut exclusion_masks, &mut seen);
        }
        if let Some(c11) = load_points_txt("/workspace/no3inline-3d/n8_94_c11.txt", g.m) {
            seed_bits.push(c11);
            add_orbit(&c11, &mut exclusion_masks, &mut seen);
        }

        Self {
            exclusion_masks,
            seed_bits,
        }
    }

    #[inline]
    fn max_overlap(&self, occ: &Bits) -> u32 {
        let mut mx = 0u32;
        for m in &self.exclusion_masks {
            let ov = popcount_and(occ, m);
            if ov > mx {
                mx = ov;
            }
        }
        mx
    }

    fn completion_feasible(&self, occ: &Bits, f_bits: &Bits, core_size: u32) -> bool {
        let need_add = 95u32.saturating_sub(core_size);
        for m in &self.exclusion_masks {
            let core_out = core_size - popcount_and(occ, m);
            let f_out = popcount_bits(f_bits) - popcount_and(f_bits, m);
            if core_out + need_add.min(f_out) < 8 {
                return false;
            }
        }
        true
    }

    fn aligned_seed_pairs(&self, g: &Grid, sym: &Sym) -> Vec<Vec<P>> {
        let mut res = Vec::new();
        for sb in &self.seed_bits {
            let mut best_pairs = Vec::new();
            for oh in 0..48 {
                let img = g.transform_bits(sb, oh);
                let mut ps = Vec::new();
                for &p in &sym.pairs {
                    if get_bit(&img, p) && get_bit(&img, sym.mate[p as usize]) {
                        ps.push(p);
                    }
                }
                if ps.len() > best_pairs.len() {
                    best_pairs = ps;
                }
            }
            if best_pairs.len() >= 10 {
                res.push(best_pairs);
            }
        }
        res
    }
}

#[derive(Clone)]
struct Elite {
    occ: Bits,
    pairs: Vec<P>,
    score: i64,
}

#[derive(Default)]
struct ModeStats {
    valid_cores: usize,
    distinct_cores: usize,
    probes_90: usize,
    max_f: usize,
    max_e: usize,
    max_m: usize,
    max_m_90: usize,
    best_k: usize,
    restarts: usize,
    two_pair_hits: usize,
}

struct SharedState {
    stop: AtomicBool,
    best_k: AtomicUsize,
    save_lock: Mutex<()>,
}

fn check_and_record_witness(
    g: &Grid,
    st: &State,
    comp_pts: &[P],
    shared: &SharedState,
    label: &str,
) {
    let total_k = st.selected.len() * 2 + comp_pts.len();
    if total_k < 95 {
        return;
    }
    let mut pts = Vec::with_capacity(total_k);
    extract_bits(&st.occ, &mut pts);
    pts.extend_from_slice(comp_pts);
    if pts.len() != total_k {
        return;
    }
    if !verify_exact_cross_product(g, &pts) {
        eprintln!("WARNING: internal verifier rejected candidate K={} from {}!", total_k, label);
        return;
    }
    let prev = shared.best_k.fetch_max(total_k, Ordering::SeqCst);
    let _guard = shared.save_lock.lock().unwrap();
    let path = if total_k >= 96 {
        "/workspace/no3inline-3d/best_a3_8_96.json"
    } else {
        "/workspace/no3inline-3d/best_a3_8_95.json"
    };
    if let Err(e) = save_witness_json(g, &pts, path) {
        eprintln!("Failed to save witness to {}: {}", path, e);
    } else {
        println!(
            "\n!!! WORLD RECORD VERIFIED (0 collinear): K={} (prev {}) via {} -> saved {} !!!\n",
            total_k, prev, label, path
        );
    }
    if total_k >= 96 {
        shared.stop.store(true, Ordering::SeqCst);
    }
}

fn greedy_fill(g: &Grid, sym: &Sym, st: &mut State, target_pairs: usize, rng: &mut Rng, high_noise: bool) {
    let mut cands = Vec::with_capacity(sym.pairs.len());
    while st.selected.len() < target_pairs {
        cands.clear();
        let mut min_raw = u8::MAX;
        for &p in &sym.pairs {
            if !st.in_sel[p as usize] {
                let r = st.raw[p as usize];
                if r < min_raw {
                    min_raw = r;
                }
            }
        }
        let thresh = if high_noise { min_raw.saturating_add(2) } else { min_raw };
        for &p in &sym.pairs {
            if !st.in_sel[p as usize] && st.raw[p as usize] <= thresh {
                cands.push(p);
            }
        }
        if cands.is_empty() {
            break;
        }
        let pick = cands[rng.gen_range(cands.len())];
        st.add_pair(g, sym, pick);
    }
}

fn phase_a_reach_valid(
    g: &Grid,
    sym: &Sym,
    st: &mut State,
    target_pairs: usize,
    rng: &mut Rng,
    deadline: Instant,
    shared: &SharedState,
) -> bool {
    let mut tabu = vec![0u32; g.n_pts];
    let mut iter = 0u32;
    let mut best_ex = st.ex;
    let mut no_imp = 0u32;
    let mut total_no_imp = 0u32;

    let mut bad_sel = Vec::with_capacity(target_pairs);

    while st.ex > 0 {
        if (iter & 63) == 0 && (Instant::now() >= deadline || shared.stop.load(Ordering::Relaxed)) {
            return false;
        }
        iter += 1;
        bad_sel.clear();
        for (idx, &p) in st.selected.iter().enumerate() {
            if st.bad[p as usize] > 0 {
                bad_sel.push((idx, p));
            }
        }
        if bad_sel.is_empty() {
            return st.ex == 0;
        }

        // Sample up to 3 selected pairs with bad[i] > 0
        let sample_n = bad_sel.len().min(3);
        let mut best_new_ex = i32::MAX;
        let mut best_moves: Vec<(usize, P, P)> = Vec::with_capacity(16);

        for s_idx in 0..sample_n {
            let pick = s_idx + rng.gen_range(bad_sel.len() - s_idx);
            bad_sel.swap(s_idx, pick);
            let (sel_idx, rem_i) = bad_sel[s_idx];

            for &add_j in &sym.pairs {
                if st.in_sel[add_j as usize] {
                    continue;
                }
                let nx = st.swap_excess(g, sym, rem_i, add_j);
                let is_tabu = tabu[add_j as usize] > iter;
                if is_tabu && nx >= best_ex && nx > 0 {
                    continue;
                }
                if nx < best_new_ex {
                    best_new_ex = nx;
                    best_moves.clear();
                    best_moves.push((sel_idx, rem_i, add_j));
                } else if nx == best_new_ex && best_moves.len() < 16 {
                    best_moves.push((sel_idx, rem_i, add_j));
                }
            }
        }

        if best_moves.is_empty() {
            // Kick
            let k = 3 + rng.gen_range(4);
            for _ in 0..k.min(st.selected.len()) {
                let idx = rng.gen_range(st.selected.len());
                st.remove_pair_at(g, sym, idx);
            }
            greedy_fill(g, sym, st, target_pairs, rng, false);
            no_imp = 0;
            continue;
        }

        let (sel_idx, rem_i, add_j) = best_moves[rng.gen_range(best_moves.len())];
        st.remove_pair_at(g, sym, sel_idx);
        st.add_pair(g, sym, add_j);
        tabu[rem_i as usize] = iter + 5 + rng.gen_range(7) as u32;

        if st.ex < best_ex {
            best_ex = st.ex;
            no_imp = 0;
            total_no_imp = 0;
        } else {
            no_imp += 1;
            total_no_imp += 1;
            if no_imp >= 128 {
                let k = 3 + rng.gen_range(4);
                for _ in 0..k.min(st.selected.len()) {
                    let idx = rng.gen_range(st.selected.len());
                    st.remove_pair_at(g, sym, idx);
                }
                greedy_fill(g, sym, st, target_pairs, rng, false);
                no_imp = 0;
            }
            if total_no_imp >= 2048 {
                return false;
            }
        }
    }
    true
}

fn score_valid_core(
    g: &Grid,
    sym: &Sym,
    st: &State,
    basins: &BasinData,
    target_add: usize,
    compute_near_tri: bool,
    shared: &SharedState,
    label: &str,
    stats: &mut ModeStats,
) -> (i64, CompletionResult, u32) {
    let ov = basins.max_overlap(&st.occ);
    let f_bits = st.free_bits();
    let core_size = (st.selected.len() * 2) as u32;
    let skip_comp = ov >= 88 || !basins.completion_feasible(&st.occ, &f_bits, core_size);

    let comp = if skip_comp {
        CompletionResult {
            max_k: 0,
            best_pts: Vec::new(),
            f_count: popcount_bits(&f_bits) as usize,
            edges: 0,
            cross_edges: 0,
            near_tri: 0,
        }
    } else {
        solve_completion(g, sym, st, target_add, compute_near_tri)
    };

    if !skip_comp && comp.f_count > stats.max_f {
        stats.max_f = comp.f_count;
    }
    if comp.edges > stats.max_e {
        stats.max_e = comp.edges;
    }
    if core_size == 92 {
        if comp.max_k > stats.max_m {
            stats.max_m = comp.max_k;
        }
    } else if core_size == 90 {
        if comp.max_k > stats.max_m_90 {
            stats.max_m_90 = comp.max_k;
        }
    }
    let total_k = core_size as usize + comp.max_k;
    if total_k > stats.best_k {
        stats.best_k = total_k;
    }
    if total_k >= 95 {
        check_and_record_witness(g, st, &comp.best_pts, shared, label);
    }

    let n1 = popcount_bits(&st.n1_bits()) as i64;
    let n2 = popcount_bits(&st.n2_bits()) as i64;
    let excess_ov = (ov as i64 - 76).max(0);
    let p_basin = 40 * excess_ov * excess_ov;
    let q = 256 * (comp.max_k as i64)
        + 24 * (comp.f_count as i64)
        + 8 * (comp.edges as i64)
        + 12 * (comp.cross_edges as i64)
        + 6 * (comp.near_tri.min(32) as i64)
        + 4 * n1
        + n2
        - p_basin;
    (q, comp, ov)
}

fn probe_90_from_92(
    g: &Grid,
    sym: &Sym,
    st: &mut State,
    basins: &BasinData,
    shared: &SharedState,
    label: &str,
    stats: &mut ModeStats,
    full_all: bool,
    rng: &mut Rng,
) {
    let n_sel = st.selected.len();
    if n_sel != 46 {
        return;
    }
    let indices: Vec<usize> = if full_all {
        (0..n_sel).collect()
    } else {
        let mut idxs = Vec::with_capacity(4);
        for _ in 0..4 {
            idxs.push(rng.gen_range(n_sel));
        }
        idxs
    };
    let sel_copy: Vec<P> = indices.into_iter().map(|i| st.selected[i]).collect();

    for p in sel_copy {
        if shared.stop.load(Ordering::Relaxed) {
            return;
        }
        st.remove_pair(g, sym, p);
        stats.probes_90 += 1;
        let f_bits = st.free_bits();
        let f_cnt = popcount_bits(&f_bits) as usize;
        if f_cnt >= 5 {
            let ov = basins.max_overlap(&st.occ);
            if ov < 88 && basins.completion_feasible(&st.occ, &f_bits, 90) {
                let comp = solve_completion(g, sym, st, 6, false);
                if comp.max_k > stats.max_m_90 {
                    stats.max_m_90 = comp.max_k;
                }
                if 90 + comp.max_k > stats.best_k {
                    stats.best_k = 90 + comp.max_k;
                }
                if comp.max_k >= 5 {
                    check_and_record_witness(g, st, &comp.best_pts, shared, label);
                }
            }
        }
        st.add_pair(g, sym, p);
    }
}

fn enumerate_legal_swaps(g: &Grid, sym: &Sym, st: &State, out: &mut Vec<(P, P)>) {
    out.clear();
    for &j in &sym.pairs {
        if st.in_sel[j as usize] {
            continue;
        }
        let rj = st.raw[j as usize];
        if rj > 2 {
            continue;
        }
        if rj == 0 {
            for &i in &st.selected {
                out.push((i, j));
            }
        } else {
            // Find first saturated line (cnt >= 2) through j
            let mut cand_i = [0u16; 2];
            let mut c_len = 0usize;
            for &li in g.inc(j) {
                if st.cnt[li as usize] >= 2 {
                    let l_len = g.len[li as usize] as usize;
                    for k in 0..l_len {
                        let pt = g.lines[li as usize][k];
                        if get_bit(&st.occ, pt) {
                            let rep = sym.rep[pt as usize];
                            if c_len == 0 || (c_len == 1 && cand_i[0] != rep) {
                                cand_i[c_len] = rep;
                                c_len += 1;
                                if c_len == 2 {
                                    break;
                                }
                            }
                        }
                    }
                    break;
                }
            }
            for k in 0..c_len {
                let i = cand_i[k];
                if st.in_sel[i as usize] && st.swap_excess(g, sym, i, j) == 0 {
                    out.push((i, j));
                }
            }
        }
    }
}

fn try_targeted_two_pair_swap(
    g: &Grid,
    sym: &Sym,
    st: &mut State,
    basins: &BasinData,
    target_pairs: usize,
    target_add: usize,
    cur_q: i64,
    rng: &mut Rng,
    shared: &SharedState,
    label: &str,
    stats: &mut ModeStats,
) -> Option<(i64, Vec<P>, Vec<P>)> {
    // Collect incoming pairs j with 1 <= raw[j] <= 4
    let mut in_cands = Vec::new();
    for &j in &sym.pairs {
        if !st.in_sel[j as usize] {
            let r = st.raw[j as usize];
            if (1..=4).contains(&r) {
                in_cands.push(j);
            }
        }
    }
    if in_cands.is_empty() {
        return None;
    }

    let tries = in_cands.len().min(18);
    let mut best_q = cur_q;
    let mut best_move: Option<(Vec<P>, Vec<P>)> = None;

    for t in 0..tries {
        let pick = t + rng.gen_range(in_cands.len() - t);
        in_cands.swap(t, pick);
        let j = in_cands[t];

        // Gather blocker pairs {a, b} for each saturated line through j
        let mut blockers: Vec<[P; 2]> = Vec::with_capacity(4);
        let mut b_lens: Vec<usize> = Vec::with_capacity(4);
        for &li in g.inc(j) {
            if st.cnt[li as usize] >= 2 {
                let mut pair = [0u16; 2];
                let mut plen = 0usize;
                let l_len = g.len[li as usize] as usize;
                for k in 0..l_len {
                    let pt = g.lines[li as usize][k];
                    if get_bit(&st.occ, pt) {
                        let rep = sym.rep[pt as usize];
                        if st.in_sel[rep as usize] && (plen == 0 || (plen == 1 && pair[0] != rep)) {
                            pair[plen] = rep;
                            plen += 1;
                            if plen == 2 {
                                break;
                            }
                        }
                    }
                }
                if plen > 0 {
                    blockers.push(pair);
                    b_lens.push(plen);
                }
            }
        }
        if blockers.is_empty() {
            continue;
        }

        // Enumerate minimal covers of size <= 2
        let mut covers: Vec<Vec<P>> = Vec::with_capacity(4);
        fn gen_covers(
            blockers: &[[P; 2]],
            b_lens: &[usize],
            rem: &mut Vec<P>,
            out: &mut Vec<Vec<P>>,
        ) {
            // Find first unhit blocker
            let mut unhit = None;
            for (idx, b) in blockers.iter().enumerate() {
                let hit = (0..b_lens[idx]).any(|k| rem.contains(&b[k]));
                if !hit {
                    unhit = Some(idx);
                    break;
                }
            }
            match unhit {
                None => {
                    if !rem.is_empty() {
                        out.push(rem.clone());
                    }
                }
                Some(idx) => {
                    if rem.len() < 2 {
                        for k in 0..b_lens[idx] {
                            let a = blockers[idx][k];
                            rem.push(a);
                            gen_covers(blockers, b_lens, rem, out);
                            rem.pop();
                        }
                    }
                }
            }
        }
        let mut rem_tmp = Vec::with_capacity(2);
        gen_covers(&blockers, &b_lens, &mut rem_tmp, &mut covers);

        for cov in covers {
            for &r in &cov {
                st.remove_pair(g, sym, r);
            }
            st.add_pair(g, sym, j);

            if st.ex == 0 {
                if st.selected.len() == target_pairs {
                    let (q, _, _) = score_valid_core(
                        g, sym, st, basins, target_add, false, shared, label, stats,
                    );
                    if q > best_q {
                        best_q = q;
                        best_move = Some((cov.clone(), vec![j]));
                    }
                } else if st.selected.len() + 1 == target_pairs {
                    // Find free nonfixed refill pair k
                    let f_bits = st.free_bits();
                    let mut refill_cands = Vec::new();
                    for &k in &sym.pairs {
                        if !st.in_sel[k as usize] && get_bit(&f_bits, k) {
                            refill_cands.push(k);
                        }
                    }
                    let rc_try = refill_cands.len().min(6);
                    for r_idx in 0..rc_try {
                        let pk = r_idx + rng.gen_range(refill_cands.len() - r_idx);
                        refill_cands.swap(r_idx, pk);
                        let k = refill_cands[r_idx];
                        st.add_pair(g, sym, k);
                        if st.ex == 0 {
                            stats.two_pair_hits += 1;
                            let (q, _, _) = score_valid_core(
                                g, sym, st, basins, target_add, false, shared, label, stats,
                            );
                            if q > best_q {
                                best_q = q;
                                best_move = Some((cov.clone(), vec![j, k]));
                            }
                        }
                        st.remove_pair(g, sym, k);
                    }
                }
            }

            st.remove_pair(g, sym, j);
            for &r in &cov {
                st.add_pair(g, sym, r);
            }
        }
    }

    best_move.map(|(rems, adds)| (best_q, rems, adds))
}

fn barrier_crossing(
    g: &Grid,
    sym: &Sym,
    st: &mut State,
    target_pairs: usize,
    rng: &mut Rng,
    recent_hashes: &HashSet<u64>,
) -> bool {
    let saved = st.clone();
    // Make an initial perturbing move with pair-excess x = 1 (ex == 2)
    let mut best_init = None;
    let mut best_n1 = -1i32;
    for _ in 0..24 {
        let rem_idx = rng.gen_range(st.selected.len());
        let rem_i = st.selected[rem_idx];
        let add_j = sym.pairs[rng.gen_range(sym.pairs.len())];
        if st.in_sel[add_j as usize] {
            continue;
        }
        let nx = st.swap_excess(g, sym, rem_i, add_j);
        if nx == 2 || nx == 4 {
            let n1_est = 3 - st.raw[add_j as usize] as i32;
            if n1_est > best_n1 {
                best_n1 = n1_est;
                best_init = Some((rem_idx, add_j));
            }
        }
    }
    if let Some((rem_idx, add_j)) = best_init {
        st.remove_pair_at(g, sym, rem_idx);
        st.add_pair(g, sym, add_j);
    } else {
        return false;
    }

    let mut tabu = vec![0u32; g.n_pts];
    let mut bad_sel = Vec::with_capacity(target_pairs);

    for step in 1..=96u32 {
        let max_ex = if step <= 32 { 2 } else { 4 };
        bad_sel.clear();
        for (idx, &p) in st.selected.iter().enumerate() {
            if st.bad[p as usize] > 0 {
                bad_sel.push((idx, p));
            }
        }
        if bad_sel.is_empty() && st.ex == 0 {
            let h = hash_bits(&st.occ);
            if !recent_hashes.contains(&h) {
                return true;
            }
        }
        let sample_n = bad_sel.len().min(3);
        let mut best_ex = i32::MAX;
        let mut best_mv = None;

        for s_idx in 0..sample_n {
            let pick = s_idx + rng.gen_range(bad_sel.len() - s_idx);
            bad_sel.swap(s_idx, pick);
            let (sel_idx, rem_i) = bad_sel[s_idx];
            for &add_j in &sym.pairs {
                if st.in_sel[add_j as usize] || tabu[add_j as usize] > step {
                    continue;
                }
                let nx = st.swap_excess(g, sym, rem_i, add_j);
                if nx <= max_ex && nx < best_ex {
                    best_ex = nx;
                    best_mv = Some((sel_idx, rem_i, add_j));
                }
            }
        }
        if let Some((sel_idx, rem_i, add_j)) = best_mv {
            st.remove_pair_at(g, sym, sel_idx);
            st.add_pair(g, sym, add_j);
            tabu[rem_i as usize] = step + 6 + rng.gen_range(6) as u32;
            if st.ex == 0 {
                let h = hash_bits(&st.occ);
                if !recent_hashes.contains(&h) {
                    return true;
                }
            }
        } else {
            break;
        }
    }

    *st = saved;
    false
}

fn update_elites(g: &Grid, elites: &mut Vec<Elite>, st: &State, score: i64) -> bool {
    let mut best_match: Option<(usize, u32)> = None;
    for (idx, el) in elites.iter().enumerate() {
        // Compute max overlap over 48 O_h transforms
        let mut max_ov = 0u32;
        for oh in 0..48 {
            let img = g.transform_bits(&st.occ, oh);
            let ov = popcount_and(&img, &el.occ);
            if ov > max_ov {
                max_ov = ov;
            }
        }
        let changed = (st.selected.len() * 2) as u32 - max_ov;
        if changed < 12 {
            best_match = Some((idx, changed));
            break;
        }
    }

    if let Some((idx, _)) = best_match {
        if score > elites[idx].score {
            elites[idx] = Elite {
                occ: st.occ,
                pairs: st.selected.clone(),
                score,
            };
            return true;
        }
        return false;
    }

    if elites.len() < 16 {
        elites.push(Elite {
            occ: st.occ,
            pairs: st.selected.clone(),
            score,
        });
        return true;
    }

    if let Some((min_idx, min_el)) = elites.iter().enumerate().min_by_key(|(_, e)| e.score) {
        if score > min_el.score {
            elites[min_idx] = Elite {
                occ: st.occ,
                pairs: st.selected.clone(),
                score,
            };
            return true;
        }
    }
    false
}

fn run_mode_segment(
    g: &Grid,
    sym: &Sym,
    basins: &BasinData,
    seed_pairs: &[Vec<P>],
    elites: &mut Vec<Elite>,
    target_pairs: usize,
    duration: Duration,
    rng: &mut Rng,
    shared: &SharedState,
    stats: &mut ModeStats,
) {
    let deadline = Instant::now() + duration;
    let target_add = if target_pairs == 46 { 4 } else { 6 };
    let label = format!("{}_{}+{}", sym.inv.name(), target_pairs, if target_pairs == 46 { 3 } else { 5 });

    let mut st = State::new(g, sym);
    let mut seen_cores: HashSet<u64> = HashSet::new();
    let mut recent_ring: VecDeque<u64> = VecDeque::with_capacity(260);
    let mut recent_set: HashSet<u64> = HashSet::new();
    let mut legal_moves: Vec<(P, P)> = Vec::with_capacity(256);

    while Instant::now() < deadline && !shared.stop.load(Ordering::Relaxed) {
        stats.restarts += 1;
        st.reset(g);

        // Restart distribution: 50% fresh, 25% elite destroy, 15% aligned seed destroy, 10% high-noise destroy
        let roll = rng.gen_f64();
        if roll < 0.50 || (elites.is_empty() && seed_pairs.is_empty()) {
            greedy_fill(g, sym, &mut st, target_pairs, rng, false);
        } else if roll < 0.75 && !elites.is_empty() {
            let el = &elites[rng.gen_range(elites.len())];
            for &p in &el.pairs {
                if st.selected.len() < target_pairs && !st.in_sel[p as usize] {
                    st.add_pair(g, sym, p);
                }
            }
            let d = (10 + rng.gen_range(9)).min(st.selected.len());
            for _ in 0..d {
                let idx = rng.gen_range(st.selected.len());
                st.remove_pair_at(g, sym, idx);
            }
            greedy_fill(g, sym, &mut st, target_pairs, rng, false);
        } else if roll < 0.90 && !seed_pairs.is_empty() {
            let sp = &seed_pairs[rng.gen_range(seed_pairs.len())];
            let mut tmp = sp.clone();
            // Shuffle and keep target_pairs - destroy
            for i in 0..tmp.len() {
                let j = i + rng.gen_range(tmp.len() - i);
                tmp.swap(i, j);
            }
            let d = 12 + rng.gen_range(9);
            let keep = target_pairs.saturating_sub(d).min(tmp.len());
            for &p in &tmp[..keep] {
                st.add_pair(g, sym, p);
            }
            greedy_fill(g, sym, &mut st, target_pairs, rng, false);
        } else {
            // High-noise destroy
            if !elites.is_empty() {
                let el = &elites[rng.gen_range(elites.len())];
                for &p in &el.pairs {
                    if st.selected.len() < target_pairs && !st.in_sel[p as usize] {
                        st.add_pair(g, sym, p);
                    }
                }
                let d = (18 + rng.gen_range(9)).min(st.selected.len());
                for _ in 0..d {
                    let idx = rng.gen_range(st.selected.len());
                    st.remove_pair_at(g, sym, idx);
                }
            }
            greedy_fill(g, sym, &mut st, target_pairs, rng, true);
        }

        if !phase_a_reach_valid(g, sym, &mut st, target_pairs, rng, deadline, shared) {
            continue;
        }

        // Phase B: walk valid cores
        let mut tabu = vec![0u32; g.n_pts];
        let mut step = 0u32;
        let mut stag = 0u32;
        let mut valid_steps_since_probe = 0u32;

        let (mut cur_q, _, _) = score_valid_core(
            g, sym, &st, basins, target_add, true, shared, &label, stats,
        );
        let mut best_walk_q = cur_q;

        loop {
            if Instant::now() >= deadline || shared.stop.load(Ordering::Relaxed) {
                break;
            }
            step += 1;
            stats.valid_cores += 1;
            let h = hash_bits(&st.occ);
            let is_new = seen_cores.insert(h);
            if is_new {
                stats.distinct_cores += 1;
            }
            if recent_set.insert(h) {
                recent_ring.push_back(h);
                if recent_ring.len() > 256 {
                    if let Some(old) = recent_ring.pop_front() {
                        recent_set.remove(&old);
                    }
                }
            }

            if target_pairs == 46 {
                valid_steps_since_probe += 1;
                if valid_steps_since_probe >= 4 {
                    valid_steps_since_probe = 0;
                    probe_90_from_92(g, sym, &mut st, basins, shared, &label, stats, false, rng);
                }
            }

            enumerate_legal_swaps(g, sym, &st, &mut legal_moves);
            let mut best_mv: Option<(P, P, i64)> = None;

            if !legal_moves.is_empty() {
                let sample_n = legal_moves.len().min(12);
                for s_idx in 0..sample_n {
                    let pick = s_idx + rng.gen_range(legal_moves.len() - s_idx);
                    legal_moves.swap(s_idx, pick);
                    let (rem_i, add_j) = legal_moves[s_idx];
                    if tabu[add_j as usize] > step && sample_n > 1 {
                        continue;
                    }
                    st.remove_pair(g, sym, rem_i);
                    st.add_pair(g, sym, add_j);
                    let nh = hash_bits(&st.occ);
                    let (mut q, _, _) = score_valid_core(
                        g, sym, &st, basins, target_add, true, shared, &label, stats,
                    );
                    if !recent_set.contains(&nh) {
                        q += 20; // favor unseen cores
                    }
                    st.remove_pair(g, sym, add_j);
                    st.add_pair(g, sym, rem_i);

                    if best_mv.is_none() || q > best_mv.unwrap().2 {
                        best_mv = Some((rem_i, add_j, q));
                    }
                }
            }

            if let Some((rem_i, add_j, q)) = best_mv {
                st.remove_pair(g, sym, rem_i);
                st.add_pair(g, sym, add_j);
                tabu[rem_i as usize] = step + 7 + rng.gen_range(9) as u32;
                cur_q = q;
                if cur_q > best_walk_q {
                    best_walk_q = cur_q;
                    stag = 0;
                    if update_elites(g, elites, &st, cur_q) && target_pairs == 46 {
                        probe_90_from_92(g, sym, &mut st, basins, shared, &label, stats, true, rng);
                    }
                } else {
                    stag += 1;
                }
            } else {
                stag = 24;
            }

            if stag >= 24 {
                // Full 90-probe on stagnation
                if target_pairs == 46 {
                    probe_90_from_92(g, sym, &mut st, basins, shared, &label, stats, true, rng);
                }
                // Try targeted 2-pair swap first
                if let Some((nq, rems, adds)) = try_targeted_two_pair_swap(
                    g, sym, &mut st, basins, target_pairs, target_add, cur_q, rng, shared, &label, stats,
                ) {
                    for &r in &rems {
                        st.remove_pair(g, sym, r);
                    }
                    for &a in &adds {
                        st.add_pair(g, sym, a);
                    }
                    cur_q = nq;
                    if cur_q > best_walk_q {
                        best_walk_q = cur_q;
                        update_elites(g, elites, &st, cur_q);
                    }
                    stag = 0;
                    continue;
                }
                // Try barrier crossing
                if barrier_crossing(g, sym, &mut st, target_pairs, rng, &recent_set) {
                    let (nq, _, _) = score_valid_core(
                        g, sym, &st, basins, target_add, true, shared, &label, stats,
                    );
                    cur_q = nq;
                    stag = 0;
                    continue;
                }
                // Give up this walk and restart
                break;
            }
        }
    }
}

fn run_tests() {
    println!("=== Running Verification Tests ===");
    let invs = [
        Involution::C2Diag,
        Involution::C2Z,
        Involution::Ci,
        Involution::CsDiag,
        Involution::CsAxis,
    ];

    // Test 1: Swap delta formula & incremental state recount on m=6, 7, 8 across all 5 involutions
    for &m in &[6usize, 7, 8] {
        let g = Grid::new(m);
        let mut rng = Rng::new(12345 + m as u64);
        for &inv in &invs {
            let sym = Sym::new(&g, inv);
            let mut st = State::new(&g, &sym);
            let target_p = (sym.pairs.len() / 5).max(5).min(46);
            greedy_fill(&g, &sym, &mut st, target_p, &mut rng, true);

            for _ in 0..200 {
                let rem_idx = rng.gen_range(st.selected.len());
                let rem_i = st.selected[rem_idx];
                let mut add_j = sym.pairs[rng.gen_range(sym.pairs.len())];
                while st.in_sel[add_j as usize] {
                    add_j = sym.pairs[rng.gen_range(sym.pairs.len())];
                }
                let pred_ex = st.swap_excess(&g, &sym, rem_i, add_j);
                st.remove_pair_at(&g, &sym, rem_idx);
                st.add_pair(&g, &sym, add_j);
                assert_eq!(
                    pred_ex, st.ex,
                    "Swap excess mismatch on m={} inv={:?}: pred={} actual={}",
                    m, inv, pred_ex, st.ex
                );
            }

            // Full recount check
            let mut exact_cnt = vec![0u8; g.lines.len()];
            let mut exact_ex = 0i32;
            for li in 1..g.lines.len() {
                let mut c = 0u8;
                for k in 0..g.len[li] as usize {
                    if get_bit(&st.occ, g.lines[li][k]) {
                        c += 1;
                    }
                }
                exact_cnt[li] = c;
                if c > 2 {
                    exact_ex += (c - 2) as i32;
                }
                assert_eq!(c, st.cnt[li], "cnt mismatch m={} inv={:?}", m, inv);
            }
            assert_eq!(exact_ex, st.ex, "ex mismatch m={} inv={:?}", m, inv);

            for p in 0..g.n_pts {
                let r = sym.rep[p];
                let mut exact_r = 0u8;
                let mut exact_b = 0u8;
                for &li in g.inc(p as P) {
                    if exact_cnt[li as usize] >= 2 {
                        exact_r += 1;
                    }
                    if exact_cnt[li as usize] >= 3 {
                        exact_b += 1;
                    }
                }
                assert_eq!(exact_r, st.raw[r as usize], "raw mismatch m={} inv={:?} p={}", m, inv, p);
                assert_eq!(exact_b, st.bad[r as usize], "bad mismatch m={} inv={:?} p={}", m, inv, p);
                for bk in 0..3u8 {
                    let expected = exact_r == bk;
                    let actual = get_bit(&st.bucket[bk as usize], p as P);
                    assert_eq!(expected, actual, "bucket[{}] mismatch m={} inv={:?}", bk, m, inv);
                }
            }
        }
        println!("  [PASS] m={}: 1,000 swaps + full recount across all 5 involutions (lines={})", m, g.lines.len() - 1);
    }

    // Test 2: Exact completion oracle vs brute-force 3D integer cross product on m=6 and m=7
    for &(m, target_p, target_add) in &[(6usize, 24usize, 4usize), (7usize, 32usize, 5usize)] {
        let g = Grid::new(m);
        let sym = Sym::new(&g, Involution::C2Diag);
        let shared = SharedState {
            stop: AtomicBool::new(false),
            best_k: AtomicUsize::new(0),
            save_lock: Mutex::new(()),
        };
        let mut rng = Rng::new(999 + m as u64);
        let mut checked = 0usize;
        let mut max_found_k = 0usize;
        let mut max_found_add = 0usize;

        for _ in 0..100 {
            let mut st = State::new(&g, &sym);
            greedy_fill(&g, &sym, &mut st, target_p, &mut rng, false);
            let ok = phase_a_reach_valid(
                &g,
                &sym,
                &mut st,
                target_p,
                &mut rng,
                Instant::now() + Duration::from_secs(2),
                &shared,
            );
            if !ok {
                continue;
            }
            let comp = solve_completion(&g, &sym, &st, target_add, true);
            let mut full_pts = Vec::new();
            extract_bits(&st.occ, &mut full_pts);
            assert!(
                verify_exact_cross_product(&g, &full_pts),
                "Valid core failed cross-product check on m={}",
                m
            );
            full_pts.extend_from_slice(&comp.best_pts);
            assert!(
                verify_exact_cross_product(&g, &full_pts),
                "Completion failed exact cross-product check on m={}",
                m
            );

            // Brute-force verify on small |F| <= 12 that no larger valid subset exists (when comp.max_k < target_add)
            if comp.f_count <= 12 && comp.max_k < target_add {
                let mut f_vec = Vec::new();
                extract_bits(&st.free_bits(), &mut f_vec);
                let mut core_pts = Vec::new();
                extract_bits(&st.occ, &mut core_pts);
                let mut bf_max = 0usize;
                for mask in 1u32..(1u32 << f_vec.len()) {
                    let pc = mask.count_ones() as usize;
                    if pc <= bf_max || pc > target_add {
                        continue;
                    }
                    let mut cand_pts = core_pts.clone();
                    for bit in 0..f_vec.len() {
                        if (mask >> bit) & 1 != 0 {
                            cand_pts.push(f_vec[bit]);
                        }
                    }
                    if verify_exact_cross_product(&g, &cand_pts) {
                        bf_max = pc;
                    }
                }
                assert_eq!(
                    bf_max, comp.max_k,
                    "Brute-force max {} != oracle {} on m={}",
                    bf_max, comp.max_k, m
                );
            }

            max_found_add = max_found_add.max(comp.max_k);
            max_found_k = max_found_k.max(full_pts.len());
            checked += 1;
            if checked >= 30 {
                break;
            }
        }
        println!(
            "  [PASS] m={}: {} valid {}-pair cores verified vs exact 3D cross products (max add={}, max K={})",
            m, checked, target_p, max_found_add, max_found_k
        );
    }

    // Test 3: Check 48-mask basin loading on m=8
    let g8 = Grid::new(8);
    let basins = BasinData::load(&g8);
    println!(
        "  [PASS] m=8: geometry lines={}, basin exclusion masks={}, seeds={}",
        g8.lines.len() - 1,
        basins.exclusion_masks.len(),
        basins.seed_bits.len()
    );
    println!("=== ALL TESTS PASSED ===");
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--test") {
        run_tests();
        return;
    }

    let mut epochs: usize = 10;
    let mut epoch_secs: u64 = 120;
    let mut i = 1;
    while i < args.len() {
        if args[i] == "--epochs" && i + 1 < args.len() {
            epochs = args[i + 1].parse().unwrap_or(10);
            i += 2;
        } else if args[i] == "--epoch-secs" && i + 1 < args.len() {
            epoch_secs = args[i + 1].parse().unwrap_or(120);
            i += 2;
        } else {
            i += 1;
        }
    }

    let g = Arc::new(Grid::new(8));
    let basins = Arc::new(BasinData::load(&g));
    let shared = Arc::new(SharedState {
        stop: AtomicBool::new(false),
        best_k: AtomicUsize::new(94),
        save_lock: Mutex::new(()),
    });

    let base_seed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos() as u64;

    println!(
        "=== search46p3 starting on [8]^3: 3 workers, {} epochs x {}s = {}s total ===",
        epochs,
        epoch_secs,
        epochs as u64 * epoch_secs
    );
    println!(
        "Geometry: {} pts, {} maximal lines | Basin exclusion masks: {} | Seeds: {}",
        g.n_pts,
        g.lines.len() - 1,
        basins.exclusion_masks.len(),
        basins.seed_bits.len()
    );

    let start_time = Instant::now();

    // Scale segment durations proportionally to epoch_secs (baseline 120s)
    let scale = |s: u64| -> Duration {
        let v = (s * epoch_secs + 60) / 120;
        Duration::from_secs(v.max(1))
    };

    let worker_specs: Vec<(usize, Vec<(Involution, usize, u64)>)> = vec![
        (0, vec![(Involution::C2Diag, 46, 90), (Involution::C2Diag, 45, 30)]),
        (1, vec![(Involution::C2Z, 46, 90), (Involution::C2Z, 45, 30)]),
        (
            2,
            vec![
                (Involution::Ci, 46, 50),
                (Involution::Ci, 45, 15),
                (Involution::CsDiag, 45, 40),
                (Involution::CsAxis, 46, 15),
            ],
        ),
    ];

    let all_stats: Vec<Mutex<Vec<(String, ModeStats)>>> = (0..3)
        .map(|_| Mutex::new(Vec::new()))
        .collect();

    thread::scope(|scope| {
        for (wid, schedule) in &worker_specs {
            let wid = *wid;
            let schedule = schedule.clone();
            let g = Arc::clone(&g);
            let basins = Arc::clone(&basins);
            let shared = Arc::clone(&shared);
            let stats_slot = &all_stats[wid];

            scope.spawn(move || {
                let mut rng = Rng::new(base_seed ^ ((wid as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15)));
                let mut syms: Vec<Sym> = Vec::new();
                let mut seeds_per_seg: Vec<Vec<Vec<P>>> = Vec::new();
                let mut elites_per_seg: Vec<Vec<Elite>> = Vec::new();
                let mut stats_per_seg: Vec<(String, ModeStats)> = Vec::new();

                for &(inv, tp, _) in &schedule {
                    let sym = Sym::new(&g, inv);
                    let sp = basins.aligned_seed_pairs(&g, &sym);
                    let lbl = format!("{}_{}+{}", inv.name(), tp, if tp == 46 { 3 } else { 5 });
                    syms.push(sym);
                    seeds_per_seg.push(sp);
                    elites_per_seg.push(Vec::new());
                    stats_per_seg.push((lbl, ModeStats::default()));
                }

                for ep in 0..epochs {
                    if shared.stop.load(Ordering::Relaxed) {
                        break;
                    }
                    for (s_idx, &(_inv, tp, base_sec)) in schedule.iter().enumerate() {
                        if shared.stop.load(Ordering::Relaxed) {
                            break;
                        }
                        run_mode_segment(
                            &g,
                            &syms[s_idx],
                            &basins,
                            &seeds_per_seg[s_idx],
                            &mut elites_per_seg[s_idx],
                            tp,
                            scale(base_sec),
                            &mut rng,
                            &shared,
                            &mut stats_per_seg[s_idx].1,
                        );
                    }
                    let elapsed = start_time.elapsed().as_secs();
                    let mut summary = String::new();
                    for (lbl, st) in &stats_per_seg {
                        summary.push_str(&format!(
                            " | {}: dist={} valid={} p90={} maxF={} maxE={} maxM={}/{} bestK={}",
                            lbl,
                            st.distinct_cores,
                            st.valid_cores,
                            st.probes_90,
                            st.max_f,
                            st.max_e,
                            st.max_m,
                            st.max_m_90,
                            st.best_k
                        ));
                    }
                    println!("[t={:4}s] W{} ep {}/{}{}", elapsed, wid, ep + 1, epochs, summary);
                    let _ = std::io::stdout().flush();
                }

                *stats_slot.lock().unwrap() = stats_per_seg;
            });
        }
    });

    println!("\n=== FINAL SUMMARY (elapsed {}s, global best K={}) ===", start_time.elapsed().as_secs(), shared.best_k.load(Ordering::SeqCst));
    for (wid, slot) in all_stats.iter().enumerate() {
        let guard = slot.lock().unwrap();
        for (lbl, st) in guard.iter() {
            println!(
                "W{} {:14}: restarts={:5} valid={:7} distinct={:7} probes90={:7} 2pairHits={:5} maxF={:2} maxE={:3} maxM92={} maxM90={} bestK={}",
                wid, lbl, st.restarts, st.valid_cores, st.distinct_cores, st.probes_90, st.two_pair_hits, st.max_f, st.max_e, st.max_m, st.max_m_90, st.best_k
            );
        }
    }
}
