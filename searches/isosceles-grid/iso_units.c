// iso_units.c: a tabu search for sets of grid points with no isosceles triple (from each point all distances
// to the others differ; the flat triple with a midpoint counts), where the set is built from UNITS of fixed kinds:
//   q  a rectangle of four cells, the images of one cell under both mirrors of the square
//   y  a pair of cells, mirror images under y -> SIDE-1-y        x  the same for x -> SIDE-1-x
//   r  a pair, images under the half turn                         t  a pair, images under x <-> y
//   s  a single cell
// The numbers of units of each kind are fixed for a run ("q14,y1,s1" is 14 rectangles, a pair and a single: 59
// points). A move takes one unit out and puts another of the same kind in; the search lowers the number of bad
// triples and writes the set when it is zero.
//
//   iso_units SIDE COMPOSITION SEED MAXMOVES OUTPREFIX [init=FILE] [tt=6] [tr=6] [stall=5000] [kick=3] [greedy=85]
//             [walk=0|1] [quiet=0|1] [debug=0|1]
//
// walk=1: after a set is written the search does not stop: it kicks and looks for another (each is tested for
// single cells that could still be added, and the larger set is written if there are any).
// Every set it writes is to be checked by an independent checker: this program is the search, not the proof.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

#define MAXC 4096
#define NT 13
static const char TYPES[NT + 1] = "syxrtaqYXRQPH";
typedef struct { int type, nc, c[4], ok; } Unit;
static int n, N, D, K;
static uint16_t *didx;
static uint8_t *cnt;
static int A[MAXC], inS[MAXC], S[MAXC], posS[MAXC], acc[MAXC];
static Unit *units; static int nunits, first[NT + 1];
static int chosen[MAXC], nchosen, want[NT];
static char isch[16 * MAXC];
static long tabu_in[16 * MAXC], tabu_out[16 * MAXC];
#define SEEN (1u << 23)
static uint64_t *seen, zob[MAXC]; static long hist[32], distinct, cut; static int bestsize;
static uint64_t rs;
static inline uint64_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static inline int rint_(int m) { return (int)(rnd() % (uint64_t)m); }
#define DI(u, v) didx[(size_t)(u) * N + (v)]

static void add_pt(int q) {
    const uint16_t *dq = didx + (size_t)q * N;
    for (int v = 0; v < N; v++) { if (v == q) continue; uint8_t *c = &cnt[(size_t)v * D + dq[v]]; A[v] += *c; (*c)++; }
    posS[q] = K; S[K++] = q; inS[q] = 1;
}
static void rem_pt(int q) {
    const uint16_t *dq = didx + (size_t)q * N;
    for (int v = 0; v < N; v++) { if (v == q) continue; uint8_t *c = &cnt[(size_t)v * D + dq[v]]; (*c)--; A[v] -= *c; }
    int i = posS[q]; S[i] = S[--K]; posS[S[i]] = i; inS[q] = 0;
}
static int cost_of(int v) {          // bad triples that contain v, in S with v
    int c = A[v]; const uint16_t *dv = didx + (size_t)v * N; int self = inS[v];
    for (int i = 0; i < K; i++) { int p = S[i]; if (p == v) continue; c += cnt[(size_t)p * D + dv[p]] - self; }
    return c;
}
static long total(void) { long f = 0; for (int i = 0; i < K; i++) f += A[S[i]]; return f; }
static void eval_all(void) {
    for (int v = 0; v < N; v++) acc[v] = A[v];
    for (int i = 0; i < K; i++) { int p = S[i]; const uint8_t *row = cnt + (size_t)p * D; const uint16_t *dp = didx + (size_t)p * N;
        for (int v = 0; v < N; v++) acc[v] += row[dp[v]]; }
}
static int bis(int a, int b) { int c = 0; const uint16_t *da = didx + (size_t)a * N, *db = didx + (size_t)b * N; for (int i = 0; i < K; i++) c += da[S[i]] == db[S[i]]; return c; }
static int unit_free(const Unit *u) { for (int i = 0; i < u->nc; i++) if (inS[u->c[i]]) return 0; return 1; }
// the bad triples that adding the whole unit would make (acc must be fresh); gives up early above `limit`
static int unit_cost(const Unit *u, int limit) {
    int c = 0; for (int i = 0; i < u->nc; i++) c += acc[u->c[i]];
    if (c > limit) return c;
    for (int i = 0; i < u->nc; i++) for (int j = i + 1; j < u->nc; j++) { int a = u->c[i], b = u->c[j], d = DI(a, b); c += cnt[(size_t)a * D + d] + cnt[(size_t)b * D + d]; }
    if (c > limit) return c;
    for (int i = 0; i < u->nc; i++) for (int j = i + 1; j < u->nc; j++) c += bis(u->c[i], u->c[j]);
    return c;
}
// The largest number of single cells that can be added to the good set S, by exhaustive search over the cells
// that fit one by one. Leaves S as it was. ext_best is the number found; ext_set the cells; ext_nodes counts work.
static int ext_best, ext_set[64], ext_cur[64]; static long ext_nodes, ext_limit = 3000000;
static void ext(const int *cand, int nc, int depth) {
    if (depth > ext_best) { ext_best = depth; memcpy(ext_set, ext_cur, sizeof(int) * depth); }
    if (depth >= 60 || ++ext_nodes > ext_limit) return;
    int *next = malloc(sizeof(int) * (nc + 1));
    for (int i = 0; i < nc && depth + (nc - i) > ext_best; i++) {
        int v = cand[i]; add_pt(v); ext_cur[depth] = v; int m = 0;
        for (int j = i + 1; j < nc; j++) if (cost_of(cand[j]) == 0) next[m++] = cand[j];
        ext(next, m, depth + 1); rem_pt(v);
    }
    free(next);
}
static void put(int id) { Unit *u = &units[id]; for (int i = 0; i < u->nc; i++) add_pt(u->c[i]); isch[id] = 1; chosen[nchosen++] = id; }
static void take(int k) { Unit *u = &units[chosen[k]]; for (int i = 0; i < u->nc; i++) rem_pt(u->c[i]); isch[chosen[k]] = 0; chosen[k] = chosen[--nchosen]; }
static int random_free_unit(int t) { for (int tries = 0; tries < 100000; tries++) { int id = first[t] + rint_(first[t + 1] - first[t]); if (units[id].ok && unit_free(&units[id])) return id; } return -1; }
static void write_set(const char *prefix, const char *tag, long it, double secs, long serial) {
    char name[600]; snprintf(name, sizeof name, "%s_%d%s_%ld.json", prefix, K, tag, serial); FILE *f = fopen(name, "w");
    int m = 0; fprintf(f, "["); for (int v = 0; v < N; v++) if (inS[v]) fprintf(f, "%s[%d, %d]", m++ ? ", " : "", v / n, v % n); fprintf(f, "]\n"); fclose(f);
    printf("FOUND %d points after %ld moves, %.1f s: %s\n", K, it, secs, name); fflush(stdout);
}

int main(int argc, char **argv) {
    if (argc < 6) { fprintf(stderr, "usage: iso_units SIDE COMPOSITION SEED MAXMOVES OUTPREFIX [options]\n"); return 2; }
    n = atoi(argv[1]); const char *comp = argv[2]; rs = strtoull(argv[3], 0, 10) * 0x9E3779B97F4A7C15ULL + 88172645463325252ULL;
    long maxit = atol(argv[4]); const char *prefix = argv[5]; const char *init = 0;
    int tt = 6, tr = 6, kick = 3, greedy = 85, walk = 0, quiet = 0, debug = 0, report = 0, lns = 0, rmin = 3, rmax = 12, stop = 0; char growc = 0; long stall = 5000;
    for (int i = 6; i < argc; i++) {
        if (!strncmp(argv[i], "init=", 5)) init = argv[i] + 5; else if (!strncmp(argv[i], "tt=", 3)) tt = atoi(argv[i] + 3);
        else if (!strncmp(argv[i], "tr=", 3)) tr = atoi(argv[i] + 3); else if (!strncmp(argv[i], "stall=", 6)) stall = atol(argv[i] + 6);
        else if (!strncmp(argv[i], "kick=", 5)) kick = atoi(argv[i] + 5); else if (!strncmp(argv[i], "greedy=", 7)) greedy = atoi(argv[i] + 7);
        else if (!strncmp(argv[i], "walk=", 5)) walk = atoi(argv[i] + 5); else if (!strncmp(argv[i], "quiet=", 6)) quiet = atoi(argv[i] + 6);
        else if (!strncmp(argv[i], "debug=", 6)) debug = atoi(argv[i] + 6); else if (!strncmp(argv[i], "report=", 7)) report = atoi(argv[i] + 7); else if (!strncmp(argv[i], "lns=", 4)) lns = atoi(argv[i] + 4);
        else if (!strncmp(argv[i], "grow=", 5)) growc = argv[i][5]; else if (!strncmp(argv[i], "stop=", 5)) stop = atoi(argv[i] + 5);
        else if (!strncmp(argv[i], "rmin=", 5)) rmin = atoi(argv[i] + 5); else if (!strncmp(argv[i], "rmax=", 5)) rmax = atoi(argv[i] + 5); else if (!strncmp(argv[i], "extlimit=", 9)) ext_limit = atol(argv[i] + 9); else { fprintf(stderr, "unknown option %s\n", argv[i]); return 2; }
    }
    N = n * n; if (N > MAXC) { fprintf(stderr, "the side must be at most 64\n"); return 2; }
    for (const char *p = comp; *p;) { const char *t = strchr(TYPES, *p); if (!t) { fprintf(stderr, "unknown kind %c\n", *p); return 2; } want[t - TYPES] = atoi(p + 1); p++; while (*p && *p != ',') p++; if (*p == ',') p++; }
    int maxd = 2 * (n - 1) * (n - 1) + 1; int *map = malloc(sizeof(int) * maxd); for (int i = 0; i < maxd; i++) map[i] = -1; D = 0;
    didx = malloc(sizeof(uint16_t) * (size_t)N * N);
    for (int u = 0; u < N; u++) for (int v = 0; v < N; v++) { int dx = u / n - v / n, dy = u % n - v % n, d = dx * dx + dy * dy; if (map[d] < 0) map[d] = D++; DI(u, v) = (uint16_t)map[d]; }
    cnt = calloc((size_t)N * D, 1);
    units = calloc(16 * (size_t)N, sizeof(Unit)); nunits = 0;
    for (int t = 0; t < NT; t++) { first[t] = nunits;
        for (int v = 0; v < N; v++) { int x = v / n, y = v % n, m = n - 1; Unit u; u.type = t; u.ok = 1; u.nc = 0; int img[4]; int k = 0;
            img[k++] = v; int bad = 0, ax = m, ay = m; char ty = TYPES[t];
            // the capital kinds mirror in a line through cells: X, Y, R, Q inside the first SIDE-1 columns and rows; P and H mix the two
            if (ty == 'X' || ty == 'R' || ty == 'Q') ax = m - 1;
            if (ty == 'Y' || ty == 'R' || ty == 'Q' || ty == 'P' || ty == 'H') ay = m - 1;
            #define IMG(X2, Y2) do { int x2 = (X2), y2 = (Y2); if (x2 < 0 || y2 < 0 || x2 >= n || y2 >= n) bad = 1; else img[k++] = x2 * n + y2; } while (0)
            if (ty == 'y' || ty == 'Y') IMG(x, ay - y); else if (ty == 'x' || ty == 'X') IMG(ax - x, y);
            else if (ty == 'r' || ty == 'R' || ty == 'H') IMG(ax - x, ay - y); else if (ty == 't') IMG(y, x); else if (ty == 'a') IMG(m - y, m - x);
            else if (ty == 'q' || ty == 'Q' || ty == 'P') { IMG(x, ay - y); IMG(ax - x, y); IMG(ax - x, ay - y); }
            if (bad) continue;
            int least = 1; for (int i = 1; i < k; i++) if (img[i] <= v) least = 0;
            if (k > 1 && !least) continue;                      // each unit once; a cell that is its own image makes no pair
            for (int i = 0; i < k; i++) u.c[u.nc++] = img[i];
            for (int a = 0; a < k && u.ok; a++) for (int b = 0; b < k && u.ok; b++) for (int c = b + 1; c < k; c++) if (a != b && a != c && DI(img[a], img[b]) == DI(img[a], img[c])) u.ok = 0;
            units[nunits++] = u; } }
    first[NT] = nunits;
    static char given[MAXC];
    if (init) { FILE *f = fopen(init, "r"); if (!f) { perror(init); return 2; } int x, y, ch;
        for (;;) { while ((ch = fgetc(f)) != EOF && (ch < '0' || ch > '9')) {} if (ch == EOF) break; ungetc(ch, f); if (fscanf(f, "%d", &x) != 1) break;
            while ((ch = fgetc(f)) != EOF && (ch < '0' || ch > '9')) {} if (ch == EOF) break; ungetc(ch, f); if (fscanf(f, "%d", &y) != 1) break;
            if (x < n && y < n) given[x * n + y] = 1; }
        fclose(f); }
    for (int t = NT - 1; t >= 0; t--) { int got = 0;            // the largest kinds first, from the given cells where they fit
        for (int id = first[t]; id < first[t + 1] && got < want[t]; id++) { Unit *u = &units[id]; if (!u->ok || !unit_free(u)) continue; int all = 1; for (int i = 0; i < u->nc; i++) if (!given[u->c[i]]) all = 0; if (all) { put(id); got++; } }
        while (got < want[t]) { int id = random_free_unit(t); if (id < 0) { fprintf(stderr, "no room for a unit\n"); return 2; } put(id); got++; } }
    seen = calloc(SEEN, sizeof(uint64_t)); for (int v = 0; v < N; v++) zob[v] = rnd() | 1;
    long f = total(), best = f, lastimp = 0, kicks = 0, serial = 0, extend = 0; clock_t t0 = clock();
    if (!quiet) { printf("side %d, composition %s = %d points, seed %s: start with %ld bad triples\n", n, comp, K, argv[3], f); fflush(stdout); }
    static int key[MAXC], cand[MAXC];
    if (lns) {
        // Neighbourhood search on good sets: take r points out (at random, or the r nearest to a random cell, or
        // those in a random band of rows or columns), then put back as many cells as possible by exhaustive search.
        // More than r back is a larger set; exactly r back, in other places, is another set of the same size to walk to.
        if (f != 0) { fprintf(stderr, "lns needs a good set to start from\n"); return 2; }
        long moved = 0, same = 0, worse = 0; static int out[64], cand0[MAXC], order[MAXC];
        for (long it = 1; it <= maxit; it++) {
            if (!quiet && it % 20000 == 0) { printf("  round %ld: %d points, moved %ld times to %ld distinct sets, same %ld, worse %ld, cut short %ld, %.0f s\n", it, K, moved, distinct, same, worse, cut, (double)(clock() - t0) / CLOCKS_PER_SEC); fflush(stdout); }
            int r = rmin + rint_(rmax - rmin + 1), how = rint_(3), k = 0;
            if (how == 0) { while (k < r) { int v = S[rint_(K)]; int dup = 0; for (int i = 0; i < k; i++) if (out[i] == v) dup = 1; if (!dup) out[k++] = v; } }
            else if (how == 1) { int c = rint_(N); for (int i = 0; i < K; i++) order[i] = S[i];
                for (int i = 0; i < r; i++) { int b = i; for (int j = i + 1; j < K; j++) { int dx1 = order[j] / n - c / n, dy1 = order[j] % n - c % n, dx2 = order[b] / n - c / n, dy2 = order[b] % n - c % n; if (dx1 * dx1 + dy1 * dy1 < dx2 * dx2 + dy2 * dy2) b = j; } int tmp = order[i]; order[i] = order[b]; order[b] = tmp; out[k++] = order[i]; } }
            else { int lo = rint_(n), w = 1 + rint_(4), rows = rint_(2); for (int i = 0; i < K && k < 24; i++) { int z = rows ? S[i] % n : S[i] / n; if (z >= lo && z < lo + w) out[k++] = S[i]; } if (k < 2) continue; r = k; }
            for (int i = 0; i < r; i++) rem_pt(out[i]);
            eval_all(); int nc = 0; for (int v = 0; v < N; v++) if (!inS[v] && acc[v] == 0) cand0[nc++] = v;
            for (int i = nc - 1; i > 0; i--) { int j = rint_(i + 1), tmp = cand0[i]; cand0[i] = cand0[j]; cand0[j] = tmp; }
            ext_best = 0; ext_nodes = 0; ext(cand0, nc, 0); if (ext_nodes > ext_limit) cut++;
            if (ext_best < r) { for (int i = 0; i < r; i++) add_pt(out[i]); worse++; continue; }
            int differs = 0; for (int i = 0; i < ext_best; i++) { int was = 0; for (int j = 0; j < r; j++) if (out[j] == ext_set[i]) was = 1; if (!was) differs = 1; }
            if (ext_best == r && !differs) { for (int i = 0; i < r; i++) add_pt(out[i]); same++; continue; }
            for (int i = 0; i < ext_best; i++) add_pt(ext_set[i]);
            if (total() != 0) { printf("EXTENSION WRONG\n"); return 3; }
            moved++; uint64_t h = 0; for (int i = 0; i < K; i++) h ^= zob[S[i]];
            size_t slot = h & (SEEN - 1); while (seen[slot] && seen[slot] != h) slot = (slot + 1) & (SEEN - 1);
            if (!seen[slot]) { seen[slot] = h; distinct++; }
            if (ext_best > r) { write_set(prefix, "lns", it, (double)(clock() - t0) / CLOCKS_PER_SEC, extend++); if (report && K >= report) return 0; }
        }
        write_set(prefix, "end", maxit, (double)(clock() - t0) / CLOCKS_PER_SEC, 0); return 1;
    }
    for (long it = 1; it <= maxit; it++) {
        if (f == 0) {
            double secs = (double)(clock() - t0) / CLOCKS_PER_SEC;
            if (!report) { write_set(prefix, "", it, secs, serial); if (!walk) return 0; }
            uint64_t h = 0; for (int i = 0; i < K; i++) h ^= zob[S[i]];
            size_t slot = h & (SEEN - 1); while (seen[slot] && seen[slot] != h) slot = (slot + 1) & (SEEN - 1);
            if (report && !seen[slot]) {            // a core not met before: how far can single cells extend it?
                seen[slot] = h; distinct++;
                eval_all(); static int cand0[MAXC]; int nc = 0; for (int v = 0; v < N; v++) if (!inS[v] && acc[v] == 0) cand0[nc++] = v;
                ext_best = 0; ext_nodes = 0; ext(cand0, nc, 0); hist[ext_best < 31 ? ext_best : 31]++; if (ext_nodes > ext_limit) cut++;
                if (K + ext_best > bestsize) { bestsize = K + ext_best; printf("a core of %d with %d cells that fit, extended by %d to %d (move %ld, %.0f s)\n", K, nc, ext_best, bestsize, it, secs); fflush(stdout); }
                if (K + ext_best >= report) { for (int i = 0; i < ext_best; i++) add_pt(ext_set[i]); long g = total(); if (g == 0) write_set(prefix, "x", it, secs, extend++); else printf("EXTENSION WRONG\n"); for (int i = 0; i < ext_best; i++) rem_pt(ext_set[i]); }
            }
            serial++;
            if (growc && K < stop) {             // one more unit of the growing kind, the one that makes the fewest bad triples
                int t = (int)(strchr(TYPES, growc) - TYPES), bid = -1, bc = 1 << 30, ties = 0; eval_all();
                for (int id = first[t]; id < first[t + 1]; id++) { Unit *u = &units[id]; if (!u->ok || !unit_free(u)) continue; int c = unit_cost(u, bc); if (c > bc) continue;
                    if (c < bc) { bc = c; bid = id; ties = 1; } else if (rint_(++ties) == 0) bid = id; }
                if (bid < 0) return 0;
                if (!quiet) { printf("grown to %d points after %ld moves, %.0f s\n", K + units[bid].nc, it, secs); fflush(stdout); }
                put(bid); f = total(); best = f; lastimp = it; continue;
            }
            if (!walk) return 0;
            for (int j = 0; j < kick; j++) { int k = rint_(nchosen), t = units[chosen[k]].type; take(k); int id = random_free_unit(t); put(id); }
            f = total(); best = f; lastimp = it; kicks++; continue;
        }
        int m = 0, mx = 0;
        for (int k = 0; k < nchosen; k++) { Unit *u = &units[chosen[k]]; int c = 0; for (int i = 0; i < u->nc; i++) c += cost_of(u->c[i]); key[k] = tabu_out[chosen[k]] > it ? (c > 0 ? 0 : -1) : c; if (key[k] > mx) mx = key[k]; }
        int k;
        if (mx == 0) { for (int i = 0; i < nchosen; i++) if (key[i] >= 0) cand[m++] = i; if (!m) for (int i = 0; i < nchosen; i++) cand[m++] = i; k = cand[rint_(m)]; }
        else if (rint_(100) < greedy) { for (int i = 0; i < nchosen; i++) if (key[i] == mx) cand[m++] = i; k = cand[rint_(m)]; }
        else { for (int i = 0; i < nchosen; i++) if (key[i] > 0) cand[m++] = i; k = cand[rint_(m)]; }
        int out = chosen[k], t = units[out].type; take(k); long f0 = total(); eval_all();
        int bid = -1, bc = 1 << 30, ties = 0;
        for (int id = first[t]; id < first[t + 1]; id++) { Unit *u = &units[id];
            if (!u->ok || id == out || !unit_free(u)) continue;
            int c = unit_cost(u, bc); if (c > bc) continue;
            if (tabu_in[id] > it && f0 + c >= best) continue;
            if (c < bc) { bc = c; bid = id; ties = 1; } else if (rint_(++ties) == 0) bid = id; }
        if (bid < 0) { bid = out; bc = unit_cost(&units[out], 1 << 30); }
        put(bid); f = f0 + bc;
        if (debug && f != total()) { printf("COUNT WRONG at move %ld: %ld against %ld\n", it, f, total()); return 3; }
        tabu_in[out] = it + tt + rint_(tr + 1); tabu_out[bid] = it + 2 + rint_(3);
        if (f < best) { best = f; lastimp = it; }
        if (it - lastimp > stall) {
            for (int j = 0; j < kick; j++) { int kk = rint_(nchosen), ty = units[chosen[kk]].type; take(kk); int id = random_free_unit(ty); put(id); }
            f = total(); best = f; lastimp = it; kicks++;
        }
        if (!quiet && it % 500000 == 0) { long g = total(); printf("  move %ld: %ld bad triples now, %ld kicks, %ld sets, %ld distinct, %.0f s%s", it, f, kicks, serial, distinct, (double)(clock() - t0) / CLOCKS_PER_SEC, g == f ? "" : "  COUNT WRONG");
            if (report) { printf(" | extended by:"); for (int e = 0; e < 32; e++) if (hist[e]) printf(" %d: %ld", e, hist[e]); printf(" | cut short %ld", cut); }
            printf("\n"); fflush(stdout); if (g != f) return 3; }
    }
    printf("stopped at %d points with %ld bad triples after %ld moves, %ld sets written, %.0f s\n", K, f, maxit, serial, (double)(clock() - t0) / CLOCKS_PER_SEC);
    return serial ? 0 : 1;
}
