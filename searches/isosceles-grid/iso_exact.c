// iso_exact.c: an EXHAUSTIVE search, inside one class of symmetric sets, for sets of grid points with no isosceles
// triple (from each point all distances to the others differ; the flat triple with a midpoint counts).
//
//   iso_exact SIDE KIND WANT [dump=FILE] [dumpmin=M] [maxnodes=N]
//
// KIND is one kind of unit (as in iso_units.c): q y x r t a Y X R Q P H. A set in the class is a union of units of
// that kind. The program finds every such set with at least WANT units, by depth-first search over the units in
// a fixed order, and prints how many sets of each size it met and the largest size. It cuts a branch only when the
// units still possible there cannot bring the set to WANT units, so its count of sets with WANT or more units is
// complete, and "none" means there is none in the class. dump=FILE writes every set with at least M units, one
// a line, as cell numbers x*SIDE+y.
// This program is a search and a count. It is not a proof that anyone else can check without running it.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

#define MAXU 1100
#define W ((MAXU + 63) / 64)
typedef struct { int nc, c[4]; } Unit;
static int n, N, nu, want, dumpmin = 1 << 30;
static Unit U[MAXU];
static uint64_t pairok[MAXU][W];
static uint64_t *T;                       // T[(a*nu+b)*W ..]: the units w that make no bad triple with one cell each of a, b, w
static long bysize[64], nodes, maxnodes = 0; static int best, chosen[64]; static FILE *dump;
static inline int d2(int u, int v) { int dx = u / n - v / n, dy = u % n - v % n; return dx * dx + dy * dy; }
static int bad3(int a, int b, int c) { int ab = d2(a, b), ac = d2(a, c), bc = d2(b, c); return ab == ac || ab == bc || ac == bc; }
static inline int popc(const uint64_t *s) { int c = 0; for (int i = 0; i < W; i++) c += __builtin_popcountll(s[i]); return c; }

static void dfs(const uint64_t *cand, int depth) {
    nodes++; bysize[depth]++;
    if (depth > best) { best = depth; printf("  a set of %d units\n", best); fflush(stdout); }
    if (depth >= dumpmin && dump) { for (int i = 0; i < depth; i++) for (int j = 0; j < U[chosen[i]].nc; j++) fprintf(dump, "%d ", U[chosen[i]].c[j]); fprintf(dump, "\n"); }
    int left = popc(cand); if (depth + left < want) return;
    uint64_t rest[W], next[W]; memcpy(rest, cand, sizeof rest);
    for (int w = 0; w < W; w++) while (rest[w]) {
        int u = w * 64 + __builtin_ctzll(rest[w]); rest[w] &= rest[w] - 1; left--;
        // the units after u that still fit: with u as a pair, and with u and each earlier unit as a triple
        for (int i = 0; i < W; i++) next[i] = rest[i] & pairok[u][i];
        for (int k = 0; k < depth; k++) { const uint64_t *t = T + ((size_t)chosen[k] * nu + u) * W; for (int i = 0; i < W; i++) next[i] &= t[i]; }
        chosen[depth] = u; dfs(next, depth + 1);
        if (depth + 1 + left < want) return;          // what is left here cannot reach WANT even if all of it fitted
        if (maxnodes && nodes > maxnodes) return;
    }
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage: iso_exact SIDE KIND WANT [dump=FILE] [dumpmin=M] [maxnodes=N]\n"); return 2; }
    n = atoi(argv[1]); N = n * n; char ty = argv[2][0]; want = atoi(argv[3]); int m = n - 1;
    for (int i = 4; i < argc; i++) { if (!strncmp(argv[i], "dump=", 5)) dump = fopen(argv[i] + 5, "w"); else if (!strncmp(argv[i], "dumpmin=", 8)) dumpmin = atoi(argv[i] + 8);
        else if (!strncmp(argv[i], "maxnodes=", 9)) maxnodes = atol(argv[i] + 9); else { fprintf(stderr, "unknown option %s\n", argv[i]); return 2; } }
    clock_t t0 = clock(); nu = 0;
    for (int v = 0; v < N; v++) { int x = v / n, y = v % n, img[4], k = 0, bad = 0, ax = m, ay = m; img[k++] = v;
        if (ty == 'X' || ty == 'R' || ty == 'Q') ax = m - 1;
        if (ty == 'Y' || ty == 'R' || ty == 'Q' || ty == 'P' || ty == 'H') ay = m - 1;
        #define IMG(X2, Y2) do { int x2 = (X2), y2 = (Y2); if (x2 < 0 || y2 < 0 || x2 >= n || y2 >= n) bad = 1; else img[k++] = x2 * n + y2; } while (0)
        if (ty == 'y' || ty == 'Y') IMG(x, ay - y); else if (ty == 'x' || ty == 'X') IMG(ax - x, y);
        else if (ty == 'r' || ty == 'R' || ty == 'H') IMG(ax - x, ay - y); else if (ty == 't') IMG(y, x); else if (ty == 'a') IMG(m - y, m - x);
        else if (ty == 'q' || ty == 'Q' || ty == 'P') { IMG(x, ay - y); IMG(ax - x, y); IMG(ax - x, ay - y); }
        else { fprintf(stderr, "unknown kind\n"); return 2; }
        if (bad) continue;
        int least = 1; for (int i = 1; i < k; i++) if (img[i] <= v) least = 0;
        if (!least) continue;
        int ok = 1; for (int a = 0; a < k && ok; a++) for (int b = a + 1; b < k && ok; b++) for (int c = b + 1; c < k; c++) if (bad3(img[a], img[b], img[c])) ok = 0;
        if (!ok) continue;
        if (nu >= MAXU) { fprintf(stderr, "too many units\n"); return 2; }
        U[nu].nc = k; memcpy(U[nu].c, img, sizeof(int) * k); nu++; }
    // pairs of units whose union has no bad triple
    for (int a = 0; a < nu; a++) for (int b = a + 1; b < nu; b++) { int cells[8], k = 0, ok = 1;
        for (int i = 0; i < U[a].nc; i++) cells[k++] = U[a].c[i]; for (int i = 0; i < U[b].nc; i++) cells[k++] = U[b].c[i];
        for (int i = 0; i < k && ok; i++) for (int j = i + 1; j < k && ok; j++) for (int l = j + 1; l < k; l++) if (bad3(cells[i], cells[j], cells[l])) { ok = 0; break; }
        if (ok) { pairok[a][b / 64] |= 1ULL << (b % 64); pairok[b][a / 64] |= 1ULL << (a % 64); } }
    long pairs = 0; for (int a = 0; a < nu; a++) pairs += popc(pairok[a]);
    T = calloc((size_t)nu * nu * W, sizeof(uint64_t)); if (!T) { fprintf(stderr, "no memory\n"); return 2; }
    for (int a = 0; a < nu; a++) for (int b = a + 1; b < nu; b++) { if (!(pairok[a][b / 64] >> (b % 64) & 1)) continue;
        uint64_t *t = T + ((size_t)a * nu + b) * W;
        for (int w = b + 1; w < nu; w++) { if (!(pairok[a][w / 64] >> (w % 64) & 1) || !(pairok[b][w / 64] >> (w % 64) & 1)) continue;
            int ok = 1; for (int i = 0; i < U[a].nc && ok; i++) for (int j = 0; j < U[b].nc && ok; j++) for (int l = 0; l < U[w].nc; l++) if (bad3(U[a].c[i], U[b].c[j], U[w].c[l])) { ok = 0; break; }
            if (ok) t[w / 64] |= 1ULL << (w % 64); } }
    printf("side %d, kind %c: %d units that are good alone, %ld pairs of them good together (of %ld); tables built in %.0f s; looking for %d units\n", n, ty, nu, pairs / 2, (long)nu * (nu - 1) / 2, (double)(clock() - t0) / CLOCKS_PER_SEC, want); fflush(stdout);
    uint64_t all[W]; memset(all, 0, sizeof all); for (int u = 0; u < nu; u++) all[u / 64] |= 1ULL << (u % 64);
    dfs(all, 0);
    int cut = maxnodes && nodes > maxnodes;
    printf("%s after %ld nodes, %.0f s. Largest set met: %d units (%d points). Sets met by size (complete from %d units up%s):", cut ? "STOPPED EARLY" : "search complete", nodes, (double)(clock() - t0) / CLOCKS_PER_SEC, best, best * U[0].nc, want, cut ? ", had the search finished" : "");
    for (int k = 1; k <= best; k++) printf(" %d: %ld", k, bysize[k]); printf("\n");
    if (dump) fclose(dump);
    return 0;
}
