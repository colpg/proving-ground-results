// c3.c: a tabu search for sets of points in the SIDE^3 grid with no three on a straight line (every direction
// counts). The set is built from UNITS of fixed kinds:
//   s  a single cell
//   p  a pair of cells that are images of one another under the chosen symmetry of order two
//   f  a cell that the symmetry leaves where it is
// The numbers of units of each kind are fixed for a run ("p36,f3" is 36 pairs and 3 fixed cells: 75 points). A move
// takes one unit out and puts another of the same kind in; the search lowers the number of collinear triples and
// writes the set when it is zero. With grow=KIND it then adds a unit of that kind and goes on.
//
//   c3 SIDE COMPOSITION SEED MAXMOVES OUTPREFIX [sym=none|inv|mx|dxy|hz|hd] [init=FILE] [grow=s|p|f] [stop=K]
//      [tt=6] [tr=6] [stall=5000] [kick=3] [greedy=85] [walk=0|1] [report=K] [quiet=0|1] [debug=0|1]
//
// sym: inv is the point reflection in the centre; mx the mirror x -> SIDE-1-x; dxy the mirror x <-> y; hz the half
// turn about the z axis; hd the half turn that swaps x and y and reverses z. These are the five kinds of symmetry of
// order two that a cube has. init=FILE: integers x y z x y z ... in any text.
// report=K: every good set met is extended, by exhaustive search, with as many single cells as fit, and written
// only if the total is K or more. Every set written is to be checked by an independent checker.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

#define MAXC 1000
#define MAXLPC 400
typedef struct { int type, nc, c[2]; } Unit;
static int n, N, K, nlines;
static int (*lcell)[16], *llen;                 // the cells of each line
static int lof[MAXC][MAXLPC], nlof[MAXC];      // the lines through each cell
static int *pairline;                          // the line through two cells, or -1
static int *cnt, acc[MAXC], inS[MAXC], S[MAXC], posS[MAXC], img[MAXC];
static long f;
static Unit *units; static int nunits, first[4], chosen[MAXC], nchosen, want[3];
static long *tabu_in, *tabu_out;
static const char TYPES[4] = "spf";
#define SEEN (1u << 22)
static uint64_t *seen, zob[MAXC]; static long distinct;
static uint64_t rs;
static inline uint64_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static inline int rint_(int m) { return (int)(rnd() % (uint64_t)m); }

static void add_pt(int v) {
    for (int i = 0; i < nlof[v]; i++) { int L = lof[v][i], c = cnt[L]; if (c) { f += (long)c * (c - 1) / 2; for (int j = 0; j < llen[L]; j++) acc[lcell[L][j]] += c; } cnt[L] = c + 1; }
    posS[v] = K; S[K++] = v; inS[v] = 1;
}
static void rem_pt(int v) {
    for (int i = 0; i < nlof[v]; i++) { int L = lof[v][i], c = cnt[L] - 1; if (c) { f -= (long)c * (c - 1) / 2; for (int j = 0; j < llen[L]; j++) acc[lcell[L][j]] -= c; } cnt[L] = c; }
    int i = posS[v]; S[i] = S[--K]; posS[S[i]] = i; inS[v] = 0;
}
static int member_cost(int v) { int c = 0; for (int i = 0; i < nlof[v]; i++) { int k = cnt[lof[v][i]] - 1; c += k * (k - 1) / 2; } return c; }
static int unit_free(const Unit *u) { for (int i = 0; i < u->nc; i++) if (inS[u->c[i]]) return 0; return 1; }
static int unit_cost(const Unit *u) {          // the collinear triples that adding the unit would make
    if (u->nc == 1) return acc[u->c[0]];
    int L = pairline[u->c[0] * N + u->c[1]]; return acc[u->c[0]] + acc[u->c[1]] + (L >= 0 ? cnt[L] : 0);
}
static void put(int id) { Unit *u = &units[id]; for (int i = 0; i < u->nc; i++) add_pt(u->c[i]); chosen[nchosen++] = id; }
static void take(int k) { Unit *u = &units[chosen[k]]; for (int i = 0; i < u->nc; i++) rem_pt(u->c[i]); chosen[k] = chosen[--nchosen]; }
static int random_free_unit(int t) { if (first[t + 1] == first[t]) return -1; for (int tries = 0; tries < 200000; tries++) { int id = first[t] + rint_(first[t + 1] - first[t]); if (unit_free(&units[id])) return id; } return -1; }
static long recount(void) { long g = 0; for (int L = 0; L < nlines; L++) { long c = cnt[L]; g += c * (c - 1) * (c - 2) / 6; } return g; }
static void write_set(const char *prefix, const char *tag, long it, double secs, long serial) {
    char name[600]; snprintf(name, sizeof name, "%s_%d%s_%ld.json", prefix, K, tag, serial); FILE *o = fopen(name, "w");
    int m = 0; fprintf(o, "{\"points\": ["); for (int v = 0; v < N; v++) if (inS[v]) fprintf(o, "%s[%d, %d, %d]", m++ ? ", " : "", v / (n * n), v / n % n, v % n); fprintf(o, "]}\n"); fclose(o);
    printf("FOUND %d points after %ld moves, %.1f s: %s\n", K, it, secs, name); fflush(stdout);
}
// the largest number of single cells that can be added to the good set S (exhaustive); leaves S as it was
static int ext_best, ext_set[128], ext_cur[128]; static long ext_nodes, ext_limit = 3000000;
static void ext(const int *cand, int nc, int depth) {
    if (depth > ext_best) { ext_best = depth; memcpy(ext_set, ext_cur, sizeof(int) * depth); }
    if (depth >= 120 || ++ext_nodes > ext_limit) return;
    int *next = malloc(sizeof(int) * (nc + 1));
    for (int i = 0; i < nc && depth + (nc - i) > ext_best; i++) {
        int v = cand[i]; add_pt(v); ext_cur[depth] = v; int m = 0;
        for (int j = i + 1; j < nc; j++) if (acc[cand[j]] == 0) next[m++] = cand[j];
        ext(next, m, depth + 1); rem_pt(v);
    }
    free(next);
}

int main(int argc, char **argv) {
    if (argc < 6) { fprintf(stderr, "usage: c3 SIDE COMPOSITION SEED MAXMOVES OUTPREFIX [options]\n"); return 2; }
    n = atoi(argv[1]); const char *comp = argv[2]; rs = strtoull(argv[3], 0, 10) * 0x9E3779B97F4A7C15ULL + 88172645463325252ULL;
    long maxit = atol(argv[4]); const char *prefix = argv[5], *init = 0, *sym = "none";
    int tt = 6, tr = 6, kick = 3, greedy = 85, walk = 0, quiet = 0, debug = 0, report = 0, stop = 0; char growc = 0; long stall = 5000;
    for (int i = 6; i < argc; i++) {
        if (!strncmp(argv[i], "init=", 5)) init = argv[i] + 5; else if (!strncmp(argv[i], "sym=", 4)) sym = argv[i] + 4;
        else if (!strncmp(argv[i], "tt=", 3)) tt = atoi(argv[i] + 3); else if (!strncmp(argv[i], "tr=", 3)) tr = atoi(argv[i] + 3);
        else if (!strncmp(argv[i], "stall=", 6)) stall = atol(argv[i] + 6); else if (!strncmp(argv[i], "kick=", 5)) kick = atoi(argv[i] + 5);
        else if (!strncmp(argv[i], "greedy=", 7)) greedy = atoi(argv[i] + 7); else if (!strncmp(argv[i], "walk=", 5)) walk = atoi(argv[i] + 5);
        else if (!strncmp(argv[i], "quiet=", 6)) quiet = atoi(argv[i] + 6); else if (!strncmp(argv[i], "debug=", 6)) debug = atoi(argv[i] + 6);
        else if (!strncmp(argv[i], "report=", 7)) report = atoi(argv[i] + 7); else if (!strncmp(argv[i], "grow=", 5)) growc = argv[i][5];
        else if (!strncmp(argv[i], "stop=", 5)) stop = atoi(argv[i] + 5); else if (!strncmp(argv[i], "extlimit=", 9)) ext_limit = atol(argv[i] + 9);
        else { fprintf(stderr, "unknown option %s\n", argv[i]); return 2; }
    }
    N = n * n * n; if (N > MAXC) { fprintf(stderr, "the side is too large\n"); return 2; }
    for (const char *p = comp; *p;) { const char *t = strchr(TYPES, *p); if (!t || !*p) { fprintf(stderr, "unknown kind %c\n", *p); return 2; } want[t - TYPES] = atoi(p + 1); p++; while (*p && *p != ',') p++; if (*p == ',') p++; }
    // every maximal line of the grid with three or more cells
    int cap = 64; lcell = malloc(sizeof(*lcell) * cap); llen = malloc(sizeof(int) * cap); nlines = 0; int h = (n - 1) / 2;
    pairline = malloc(sizeof(int) * (size_t)N * N); for (long i = 0; i < (long)N * N; i++) pairline[i] = -1;
    for (int dx = 0; dx <= h; dx++) for (int dy = -h; dy <= h; dy++) for (int dz = -h; dz <= h; dz++) {
        if (dx == 0 && (dy < 0 || (dy == 0 && dz <= 0))) continue;          // one of each pair of opposite directions
        int a = abs(dx), b = abs(dy), c = abs(dz), g = a; { int x = b; while (x) { int t = g % x; g = x; x = t; } x = c; while (x) { int t = g % x; g = x; x = t; } } if (g != 1) continue;
        for (int v = 0; v < N; v++) { int x = v / (n * n), y = v / n % n, z = v % n, px = x - dx, py = y - dy, pz = z - dz;
            if (px >= 0 && px < n && py >= 0 && py < n && pz >= 0 && pz < n) continue;        // not the first cell of its line
            int len = 0, cells[16]; for (int k = 0;; k++) { int qx = x + k * dx, qy = y + k * dy, qz = z + k * dz; if (qx < 0 || qx >= n || qy < 0 || qy >= n || qz < 0 || qz >= n) break; cells[len++] = qx * n * n + qy * n + qz; }
            if (len < 3) continue;
            if (nlines == cap) { cap *= 2; lcell = realloc(lcell, sizeof(*lcell) * cap); llen = realloc(llen, sizeof(int) * cap); }
            llen[nlines] = len; memcpy(lcell[nlines], cells, sizeof(int) * len);
            for (int i = 0; i < len; i++) { if (nlof[cells[i]] >= MAXLPC) { fprintf(stderr, "too many lines through a cell\n"); return 2; } lof[cells[i]][nlof[cells[i]]++] = nlines; for (int j = 0; j < len; j++) if (i != j) pairline[cells[i] * N + cells[j]] = nlines; }
            nlines++; } }
    cnt = calloc(nlines, sizeof(int));
    int m = n - 1;
    for (int v = 0; v < N; v++) { int x = v / (n * n), y = v / n % n, z = v % n, X = x, Y = y, Z = z;
        if (!strcmp(sym, "inv")) { X = m - x; Y = m - y; Z = m - z; } else if (!strcmp(sym, "mx")) X = m - x; else if (!strcmp(sym, "dxy")) { X = y; Y = x; }
        else if (!strcmp(sym, "hz")) { X = m - x; Y = m - y; } else if (!strcmp(sym, "hd")) { X = y; Y = x; Z = m - z; } else if (strcmp(sym, "none")) { fprintf(stderr, "unknown sym\n"); return 2; }
        img[v] = X * n * n + Y * n + Z; }
    units = calloc(3 * (size_t)N, sizeof(Unit)); nunits = 0;
    for (int t = 0; t < 3; t++) { first[t] = nunits;
        for (int v = 0; v < N; v++) { Unit u; u.type = t; u.nc = 1; u.c[0] = v;
            if (TYPES[t] == 'p') { if (img[v] <= v) continue; u.nc = 2; u.c[1] = img[v]; }
            if (TYPES[t] == 'f' && (img[v] != v || !strcmp(sym, "none"))) continue;
            units[nunits++] = u; } }
    first[3] = nunits; tabu_in = calloc(nunits, sizeof(long)); tabu_out = calloc(nunits, sizeof(long));
    static char given[MAXC];
    if (init) { FILE *o = fopen(init, "r"); if (!o) { perror(init); return 2; } int x[3], k = 0, ch;
        for (;;) { while ((ch = fgetc(o)) != EOF && (ch < '0' || ch > '9')) {} if (ch == EOF) break; ungetc(ch, o); if (fscanf(o, "%d", &x[k]) != 1) break; if (++k == 3) { k = 0; if (x[0] < n && x[1] < n && x[2] < n) given[x[0] * n * n + x[1] * n + x[2]] = 1; } }
        fclose(o); }
    for (int t = 1; t <= 3; t++) { int ty = t % 3, got = 0;        // pairs, then fixed cells, then singles: from the given cells where they fit
        for (int id = first[ty]; id < first[ty + 1] && got < want[ty]; id++) { Unit *u = &units[id]; if (!unit_free(u)) continue; int all = 1; for (int i = 0; i < u->nc; i++) if (!given[u->c[i]]) all = 0; if (all) { put(id); got++; } }
        while (got < want[ty]) { int id = random_free_unit(ty); if (id < 0) { fprintf(stderr, "no room for a unit of kind %c\n", TYPES[ty]); return 2; } put(id); got++; } }
    seen = calloc(SEEN, sizeof(uint64_t)); for (int v = 0; v < N; v++) zob[v] = rnd() | 1;
    long best = f, lastimp = 0, kicks = 0, serial = 0, extend = 0, hist[64] = {0}; int bestsize = 0; clock_t t0 = clock();
    if (!quiet) { printf("side %d: %d lines; composition %s = %d points, sym %s, seed %s: start with %ld collinear triples\n", n, nlines, comp, K, sym, argv[3], f); fflush(stdout); }
    static int key[MAXC], cand[MAXC], cand0[MAXC];
    for (long it = 1; it <= maxit; it++) {
        if (f == 0) {
            double secs = (double)(clock() - t0) / CLOCKS_PER_SEC;
            uint64_t hh = 0; for (int i = 0; i < K; i++) hh ^= zob[S[i]];
            size_t slot = hh & (SEEN - 1); while (seen[slot] && seen[slot] != hh) slot = (slot + 1) & (SEEN - 1);
            int fresh = !seen[slot]; if (fresh) { seen[slot] = hh; distinct++; }
            if (!report) { if (fresh && (!walk || distinct <= 3)) write_set(prefix, "", it, secs, serial); }
            else {                                      // how far can single cells extend it?
                int nc = 0; for (int v = 0; v < N; v++) if (!inS[v] && acc[v] == 0) cand0[nc++] = v;
                ext_best = 0; ext_nodes = 0; ext(cand0, nc, 0); hist[ext_best < 63 ? ext_best : 63]++;
                if (K + ext_best > bestsize) { bestsize = K + ext_best; printf("a set of %d with %d cells that fit, extended by %d to %d (move %ld, %.0f s)\n", K, nc, ext_best, bestsize, it, secs); fflush(stdout); }
                if (K + ext_best >= report) { for (int i = 0; i < ext_best; i++) add_pt(ext_set[i]); if (f == 0) write_set(prefix, "x", it, secs, extend++); else printf("EXTENSION WRONG\n"); for (int i = ext_best - 1; i >= 0; i--) rem_pt(ext_set[i]); }
            }
            serial++;
            if (growc && K < stop) {
                int t = (int)(strchr(TYPES, growc) - TYPES), bid = -1, bc = 1 << 30, ties = 0;
                for (int id = first[t]; id < first[t + 1]; id++) { Unit *u = &units[id]; if (!unit_free(u)) continue; int c = unit_cost(u); if (c < bc) { bc = c; bid = id; ties = 1; } else if (c == bc && rint_(++ties) == 0) bid = id; }
                if (bid < 0) return 0;
                if (!quiet) { printf("grown to %d points after %ld moves, %.0f s\n", K + units[bid].nc, it, secs); fflush(stdout); }
                put(bid); best = f; lastimp = it; continue;
            }
            if (!walk) return 0;
            for (int j = 0; j < kick; j++) { int k = rint_(nchosen), t = units[chosen[k]].type; take(k); int id = random_free_unit(t); put(id); }
            best = f; lastimp = it; kicks++; continue;
        }
        int mm = 0, mx = 0;
        for (int k = 0; k < nchosen; k++) { Unit *u = &units[chosen[k]]; int c = 0; for (int i = 0; i < u->nc; i++) c += member_cost(u->c[i]); key[k] = tabu_out[chosen[k]] > it ? (c > 0 ? 0 : -1) : c; if (key[k] > mx) mx = key[k]; }
        int k;
        if (mx == 0) { for (int i = 0; i < nchosen; i++) if (key[i] >= 0) cand[mm++] = i; if (!mm) for (int i = 0; i < nchosen; i++) cand[mm++] = i; k = cand[rint_(mm)]; }
        else if (rint_(100) < greedy) { for (int i = 0; i < nchosen; i++) if (key[i] == mx) cand[mm++] = i; k = cand[rint_(mm)]; }
        else { for (int i = 0; i < nchosen; i++) if (key[i] > 0) cand[mm++] = i; k = cand[rint_(mm)]; }
        int out = chosen[k], t = units[out].type; take(k); long f0 = f;
        int bid = -1, bc = 1 << 30, ties = 0;
        for (int id = first[t]; id < first[t + 1]; id++) { Unit *u = &units[id];
            if (id == out || !unit_free(u)) continue;
            int c = unit_cost(u); if (c > bc) continue;
            if (tabu_in[id] > it && f0 + c >= best) continue;
            if (c < bc) { bc = c; bid = id; ties = 1; } else if (rint_(++ties) == 0) bid = id; }
        if (bid < 0) bid = out;
        put(bid);
        if (debug && (f != recount() || (bid != out && f != f0 + bc))) { printf("COUNT WRONG at move %ld\n", it); return 3; }
        tabu_in[out] = it + tt + rint_(tr + 1); tabu_out[bid] = it + 2 + rint_(3);
        if (f < best) { best = f; lastimp = it; }
        if (it - lastimp > stall) {
            for (int j = 0; j < kick; j++) { int kk = rint_(nchosen), ty = units[chosen[kk]].type; take(kk); int id = random_free_unit(ty); put(id); }
            best = f; lastimp = it; kicks++;
        }
        if (!quiet && it % 5000000 == 0) { printf("  move %ld: %d points, %ld triples now, %ld kicks, %ld sets, %ld distinct, %.0f s", it, K, f, kicks, serial, distinct, (double)(clock() - t0) / CLOCKS_PER_SEC);
            if (report) { printf(" | extended by:"); for (int e = 0; e < 64; e++) if (hist[e]) printf(" %d: %ld", e, hist[e]); } printf("\n"); fflush(stdout); }
    }
    printf("stopped at %d points with %ld collinear triples after %ld moves, %ld sets met, %.0f s\n", K, f, maxit, serial, (double)(clock() - t0) / CLOCKS_PER_SEC);
    return serial ? 0 : 1;
}
