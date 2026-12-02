/* tex_upscale.c -- real-time upscalers for decoded RGBA8 textures (round 41, U3). See tex_upscale.h.
 *
 * lanczos  Lanczos-3, separable, on premultiplied colour (no dark halo on translucent edges), clamped to the alpha.
 * mmpx     the core rules of MMPX (McGuire and Gagiu, "Style-Preserving Pixel Art Magnification": for each source texel the
 *          four quarters take the colour of a neighbour when two neighbours form an edge it belongs to), written from the
 *          paper's description, not copied; 2x, twice for 4x. Pixel art only changes where texels repeat exactly.
 * anime4k  bilinear 2x, then the push-colour and push-gradient passes of the first Anime4K (bloc97, MIT) as I read them:
 *          thin dark lines are thinned and edges pushed toward the nearer side of the gradient. No neural network. 2x, twice for 4x.
 * Written for this project; no code of the projects named is included. */
#include "filters.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

static const char *const k_names[PSP_TU_COUNT] = { "off", "lanczos", "mmpx", "anime4k" };

int psp_tex_upscale_parse(const char *name) {
    if (!name) return -1;
    for (int i = 0; i < PSP_TU_COUNT; i++) if (!strcmp(name, k_names[i])) return i;
    return -1;
}
const char *psp_tex_upscale_name(int id) { return id >= 0 && id < PSP_TU_COUNT ? k_names[id] : "?"; }

#define CH(p, c) (((p) >> (8 * (c))) & 0xFFu)

static int clampi(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }

/* straight RGBA from premultiplied float channels (0..255) */
static uint32_t pack_unpre(float r, float g, float b, float a) {
    a = a < 0.f ? 0.f : a > 255.f ? 255.f : a;
    uint32_t R = 0, G = 0, B = 0;
    if (a >= 0.5f) {
        const float inv = 255.f / a;
        R = (uint32_t)clampi((int)(r * inv + 0.5f), 0, 255);
        G = (uint32_t)clampi((int)(g * inv + 0.5f), 0, 255);
        B = (uint32_t)clampi((int)(b * inv + 0.5f), 0, 255);
    }
    return R | (G << 8) | (B << 16) | ((uint32_t)(a + 0.5f) << 24);
}

/* ---- Lanczos ------------------------------------------------------------ */

static float lz(float x) {
    if (x == 0.f) return 1.f;
    if (x <= -3.f || x >= 3.f) return 0.f;
    const float px = 3.14159265358979f * x;
    return 3.f * sinf(px) * sinf(px / 3.f) / (px * px);
}

typedef struct { int first; float w[6]; } lz_phase;

static void lz_phases(int f, lz_phase *ph) {
    for (int p = 0; p < f; p++) {
        const float c = ((float)p + 0.5f) / (float)f - 0.5f;   /* source position of this phase, relative to texel x/f */
        const int fl = (int)floorf(c);
        ph[p].first = fl - 2;
        float sum = 0.f;
        for (int k = 0; k < 6; k++) { ph[p].w[k] = lz(c - (float)(fl - 2 + k)); sum += ph[p].w[k]; }
        for (int k = 0; k < 6; k++) ph[p].w[k] /= sum;
    }
}

static int up_lanczos(const uint32_t *src, int w, int h, int f, uint32_t *dst) {
    const int W = w * f, H = h * f;
    float *tmp = malloc((size_t)W * (size_t)h * 4u * sizeof(float));
    float *pre = malloc((size_t)w * 4u * sizeof(float));
    if (!tmp || !pre) { free(tmp); free(pre); return -1; }
    lz_phase ph[4];
    lz_phases(f, ph);
    for (int y = 0; y < h; y++) {
        for (int x = 0; x < w; x++) {
            const uint32_t p = src[(size_t)y * (size_t)w + (size_t)x];
            const float a = (float)CH(p, 3);
            const float k = a / 255.f;
            pre[x * 4 + 0] = (float)CH(p, 0) * k; pre[x * 4 + 1] = (float)CH(p, 1) * k;
            pre[x * 4 + 2] = (float)CH(p, 2) * k; pre[x * 4 + 3] = a;
        }
        float *o = tmp + (size_t)y * (size_t)W * 4u;
        for (int x = 0; x < W; x++) {
            const lz_phase *q = &ph[x % f];
            const int b = x / f + q->first;
            float s0 = 0, s1 = 0, s2 = 0, s3 = 0;
            for (int k = 0; k < 6; k++) {
                const float *s = pre + clampi(b + k, 0, w - 1) * 4;
                const float wk = q->w[k];
                s0 += s[0] * wk; s1 += s[1] * wk; s2 += s[2] * wk; s3 += s[3] * wk;
            }
            o[x * 4 + 0] = s0; o[x * 4 + 1] = s1; o[x * 4 + 2] = s2; o[x * 4 + 3] = s3;
        }
    }
    for (int y = 0; y < H; y++) {
        const lz_phase *q = &ph[y % f];
        const int b = y / f + q->first;
        const float *rows[6];
        for (int k = 0; k < 6; k++) rows[k] = tmp + (size_t)clampi(b + k, 0, h - 1) * (size_t)W * 4u;
        for (int x = 0; x < W; x++) {
            float s0 = 0, s1 = 0, s2 = 0, s3 = 0;
            for (int k = 0; k < 6; k++) {
                const float *s = rows[k] + x * 4;
                const float wk = q->w[k];
                s0 += s[0] * wk; s1 += s[1] * wk; s2 += s[2] * wk; s3 += s[3] * wk;
            }
            const float a = s3 < 0.f ? 0.f : s3 > 255.f ? 255.f : s3;   /* colour never above its alpha (premultiplied) */
            dst[(size_t)y * (size_t)W + (size_t)x] = pack_unpre(fminf(s0, a), fminf(s1, a), fminf(s2, a), a);
        }
    }
    free(tmp); free(pre);
    return 0;
}

/* ---- MMPX (2x) ---------------------------------------------------------- */

static uint32_t luma(uint32_t p) { return (CH(p, 0) + CH(p, 1) + CH(p, 2) + 1u) * (CH(p, 3) + 1u); }

static int up_mmpx2(const uint32_t *src, int w, int h, uint32_t *dst) {
#define S(dx, dy) src[(size_t)clampi(y + (dy), 0, h - 1) * (size_t)w + (size_t)clampi(x + (dx), 0, w - 1)]
    const int W = w * 2;
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            /*     P
             *   A B C
             * Q D E F R
             *   G H I
             *     S      */
            const uint32_t A = S(-1, -1), B = S(0, -1), C = S(1, -1), D = S(-1, 0), E = S(0, 0), F = S(1, 0),
                           G = S(-1, 1), H = S(0, 1), I = S(1, 1), P = S(0, -2), Q = S(-2, 0), R = S(2, 0), Sx = S(0, 2);
            uint32_t J = E, K = E, L = E, M = E;
            if (A != E || B != E || C != E || D != E || F != E || G != E || H != E || I != E) {
                const uint32_t El = luma(E), Dl = luma(D), Bl = luma(B), Fl = luma(F), Hl = luma(H);
                if (D == B && D != H && D != F && (El >= Dl || E == A) && (E == A || E == C || E == G) && (El < Dl || A != D || E != P || E != Q)) J = D;
                if (B == F && B != D && B != H && (El >= Bl || E == C) && (E == A || E == C || E == I) && (El < Bl || C != B || E != P || E != R)) K = B;
                if (H == D && H != F && H != B && (El >= Hl || E == G) && (E == A || E == G || E == I) && (El < Hl || G != H || E != Sx || E != Q)) L = H;
                if (F == H && F != B && F != D && (El >= Fl || E == I) && (E == C || E == G || E == I) && (El < Fl || I != H || E != R || E != Sx)) M = F;
            }
            uint32_t *o = dst + (size_t)(2 * y) * (size_t)W + (size_t)(2 * x);
            o[0] = J; o[1] = K; o[W] = L; o[W + 1] = M;
        }
#undef S
    return 0;
}

/* ---- Anime4K-lite (2x) -------------------------------------------------- */

typedef struct { float c[4]; } px4;   /* premultiplied RGBA, 0..255 */

static float lum4(const px4 *p) { return 0.299f * p->c[0] + 0.587f * p->c[1] + 0.114f * p->c[2] + 0.5f * p->c[3]; }

static void unpack_pre(uint32_t p, px4 *o) {
    const float a = (float)CH(p, 3), k = a / 255.f;
    o->c[0] = (float)CH(p, 0) * k; o->c[1] = (float)CH(p, 1) * k; o->c[2] = (float)CH(p, 2) * k; o->c[3] = a;
}

static void avg3(const px4 *a, const px4 *b, const px4 *c, px4 *o) {
    for (int i = 0; i < 4; i++) o->c[i] = (a->c[i] + b->c[i] + c->c[i]) * (1.f / 3.f);
}

/* neighbours 0 1 2 / 3 4 5 / 6 7 8; the triple on each side, in the order E SE S SW W NW N NE */
static const int k_tri[8][3] = { { 5, 2, 8 }, { 7, 8, 5 }, { 6, 7, 8 }, { 3, 6, 7 }, { 0, 3, 6 }, { 1, 0, 3 }, { 0, 1, 2 }, { 1, 2, 5 } };

static int up_anime4k2(const uint32_t *src, int w, int h, uint32_t *dst) {
    const int W = w * 2, H = h * 2;
    px4 *up = malloc((size_t)W * (size_t)H * sizeof(px4));
    px4 *pc = malloc((size_t)W * (size_t)H * sizeof(px4));
    float *L = malloc((size_t)W * (size_t)H * sizeof(float));
    px4 *pre = malloc((size_t)w * (size_t)h * sizeof(px4));
    if (!up || !pc || !L || !pre) { free(up); free(pc); free(L); free(pre); return -1; }
    for (size_t i = 0; i < (size_t)w * (size_t)h; i++) unpack_pre(src[i], &pre[i]);
    /* 1. bilinear 2x */
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) {
            const float sx = ((float)x + 0.5f) * 0.5f - 0.5f, sy = ((float)y + 0.5f) * 0.5f - 0.5f;
            const int x0 = (int)floorf(sx), y0 = (int)floorf(sy);
            const float fx = sx - (float)x0, fy = sy - (float)y0;
            const px4 *p00 = &pre[(size_t)clampi(y0, 0, h - 1) * (size_t)w + (size_t)clampi(x0, 0, w - 1)];
            const px4 *p10 = &pre[(size_t)clampi(y0, 0, h - 1) * (size_t)w + (size_t)clampi(x0 + 1, 0, w - 1)];
            const px4 *p01 = &pre[(size_t)clampi(y0 + 1, 0, h - 1) * (size_t)w + (size_t)clampi(x0, 0, w - 1)];
            const px4 *p11 = &pre[(size_t)clampi(y0 + 1, 0, h - 1) * (size_t)w + (size_t)clampi(x0 + 1, 0, w - 1)];
            px4 *o = &up[(size_t)y * (size_t)W + (size_t)x];
            for (int c = 0; c < 4; c++)
                o->c[c] = (p00->c[c] * (1.f - fx) + p10->c[c] * fx) * (1.f - fy) + (p01->c[c] * (1.f - fx) + p11->c[c] * fx) * fy;
            L[(size_t)y * (size_t)W + (size_t)x] = lum4(o);
        }
#define NB(img, dx, dy) (&(img)[(size_t)clampi(y + (dy), 0, H - 1) * (size_t)W + (size_t)clampi(x + (dx), 0, W - 1)])
    /* 2. push colour: a thin dark line (darker than the three texels of one side, and that side lighter than the opposite) is
     *    pulled toward the light side's average */
    static const int pairs[4][2][3] = { { { 0, 1, 2 }, { 6, 7, 8 } }, { { 1, 2, 5 }, { 3, 6, 7 } },
                                        { { 2, 5, 8 }, { 0, 3, 6 } }, { { 5, 8, 7 }, { 1, 0, 3 } } };
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) {
            const px4 *n[9];
            float nl[9];
            for (int k = 0; k < 9; k++) {
                n[k] = NB(up, k % 3 - 1, k / 3 - 1);
                nl[k] = L[(size_t)clampi(y + k / 3 - 1, 0, H - 1) * (size_t)W + (size_t)clampi(x + k % 3 - 1, 0, W - 1)];
            }
            px4 best = *n[4];
            float bestl = nl[4];
            for (int pi = 0; pi < 4; pi++)
                for (int o = 0; o < 2; o++) {
                    const int *X = pairs[pi][o], *Y = pairs[pi][1 - o];
                    const float xmin = fminf(fminf(nl[X[0]], nl[X[1]]), nl[X[2]]);
                    const float ymax = fmaxf(fmaxf(nl[Y[0]], nl[Y[1]]), nl[Y[2]]);
                    if (xmin > nl[4] && xmin > ymax) {
                        px4 av, m;
                        avg3(n[X[0]], n[X[1]], n[X[2]], &av);
                        for (int c = 0; c < 4; c++) m.c[c] = n[4]->c[c] + (av.c[c] - n[4]->c[c]) * 0.33f;
                        const float ml = lum4(&m);
                        if (ml > bestl) { best = m; bestl = ml; }
                    }
                }
            pc[(size_t)y * (size_t)W + (size_t)x] = best;
        }
    /* 3. push gradient: along the luma gradient, the texel is pulled toward the nearer of the two sides */
    for (size_t i = 0; i < (size_t)W * (size_t)H; i++) L[i] = lum4(&pc[i]);
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) {
            const px4 *n[9];
            float nl[9];
            for (int k = 0; k < 9; k++) {
                n[k] = NB(pc, k % 3 - 1, k / 3 - 1);
                nl[k] = L[(size_t)clampi(y + k / 3 - 1, 0, H - 1) * (size_t)W + (size_t)clampi(x + k % 3 - 1, 0, W - 1)];
            }
            const float gx = (nl[2] + 2 * nl[5] + nl[8]) - (nl[0] + 2 * nl[3] + nl[6]);
            const float gy = (nl[6] + 2 * nl[7] + nl[8]) - (nl[0] + 2 * nl[1] + nl[2]);
            px4 out = *n[4];
            if (fabsf(gx) + fabsf(gy) > 40.f) {
                int sec = (int)lroundf(atan2f(gy, gx) / 0.78539816f);
                sec = ((sec % 8) + 8) % 8;
                const int *X = k_tri[sec], *Y = k_tri[(sec + 4) % 8];
                px4 ax, ay;
                avg3(n[X[0]], n[X[1]], n[X[2]], &ax);
                avg3(n[Y[0]], n[Y[1]], n[Y[2]], &ay);
                const float lx = lum4(&ax), ly = lum4(&ay), lm = nl[4];
                if (lx - ly > 12.f) {
                    const px4 *t = (lx - lm) < (lm - ly) ? &ax : &ay;
                    for (int c = 0; c < 4; c++) out.c[c] = n[4]->c[c] + (t->c[c] - n[4]->c[c]) * 0.5f;
                }
            }
            dst[(size_t)y * (size_t)W + (size_t)x] = pack_unpre(out.c[0], out.c[1], out.c[2], out.c[3]);
        }
#undef NB
    free(up); free(pc); free(L); free(pre);
    return 0;
}

/* ---- entry -------------------------------------------------------------- */

int psp_tex_upscale(int algo, const uint32_t *src, int w, int h, int factor, uint32_t *dst) {
    if (!src || !dst || w <= 0 || h <= 0 || (factor != 2 && factor != 4)) return -1;
    if (algo == PSP_TU_LANCZOS) return up_lanczos(src, w, h, factor, dst);
    if (algo != PSP_TU_MMPX && algo != PSP_TU_ANIME4K) return -1;
    int (*step)(const uint32_t *, int, int, uint32_t *) = algo == PSP_TU_MMPX ? up_mmpx2 : up_anime4k2;
    if (factor == 2) return step(src, w, h, dst);
    uint32_t *mid = malloc((size_t)w * (size_t)h * 4u * sizeof(uint32_t));
    if (!mid) return -1;
    int rc = step(src, w, h, mid);
    if (rc == 0) rc = step(mid, w * 2, h * 2, dst);
    free(mid);
    return rc;
}
