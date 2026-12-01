/* The YUV420 -> ABGR8888 conversion of sceMpegAvcCsc (game/avc_csc.c) against the plain per-pixel
 * formula it replaced (copied below): every Y, U and V value, both ranges, regions that start on an
 * odd column, hang over the picture on any side, or miss it altogether, and pictures of odd size. */
#include "../avc_csc.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fails;
#define CHECK(c, ...) do { if (!(c)) { if (fails++ < 10) { printf("FAIL: " __VA_ARGS__); printf("\n"); } } } while (0)

static uint8_t clamp8(int v) { return (uint8_t)(v < 0 ? 0 : v > 255 ? 255 : v); }

/* the previous avc_convert, with the planes passed in */
static void ref_csc(const uint8_t *py, int ys, const uint8_t *pu, int us, const uint8_t *pv, int vs, int fw, int fh,
                    int full, uint32_t *dst, int stride_px, int x0, int y0, int w, int h) {
    for (int j = 0; j < h; j++) {
        int sy = y0 + j;
        uint32_t *row = dst + (size_t)j * (size_t)stride_px;
        for (int i = 0; i < w; i++) {
            int sx = x0 + i;
            if (sx < 0 || sy < 0 || sx >= fw || sy >= fh) { row[i] = 0xFF000000u; continue; }
            int Y = py[sy * ys + sx];
            int U = pu[(sy >> 1) * us + (sx >> 1)] - 128;
            int V = pv[(sy >> 1) * vs + (sx >> 1)] - 128;
            int r, g, b;
            if (full) {
                r = Y + ((91881 * V) >> 16);
                g = Y - ((22554 * U + 46802 * V) >> 16);
                b = Y + ((116130 * U) >> 16);
            } else {
                int c = (Y - 16) * 76309;
                r = (c + 104597 * V + 32768) >> 16;
                g = (c - 25675 * U - 53279 * V + 32768) >> 16;
                b = (c + 132201 * U + 32768) >> 16;
            }
            row[i] = 0xFF000000u | ((uint32_t)clamp8(b) << 16) | ((uint32_t)clamp8(g) << 8) | clamp8(r);
        }
    }
}

static unsigned rng = 12345;
static uint8_t rnd(void) { rng = rng * 1664525u + 1013904223u; return (uint8_t)(rng >> 24); }

static void compare(const uint8_t *py, int ys, const uint8_t *pu, int us, const uint8_t *pv, int vs,
                    int fw, int fh, int full, int x0, int y0, int w, int h, const char *what) {
    const int stride = w + 3;                      /* a pitch wider than the region, as the game's 512 */
    uint32_t *a = (uint32_t *)malloc((size_t)stride * (size_t)h * 4u), *b = (uint32_t *)malloc((size_t)stride * (size_t)h * 4u);
    memset(a, 0x5A, (size_t)stride * (size_t)h * 4u);
    memset(b, 0x5A, (size_t)stride * (size_t)h * 4u);
    ref_csc(py, ys, pu, us, pv, vs, fw, fh, full, a, stride, x0, y0, w, h);
    avc_csc_420(py, ys, pu, us, pv, vs, fw, fh, full, b, stride, x0, y0, w, h);
    CHECK(!memcmp(a, b, (size_t)stride * (size_t)h * 4u), "%s: full=%d region (%d,%d) %dx%d of %dx%d", what, full, x0, y0, w, h, fw, fh);
    free(a); free(b);
}

int main(void) {
    /* every value of Y, U and V: 256 x 256 chroma pairs, with luma sweeping 0..255 */
    {
        const int fw = 512, fh = 256;               /* chroma 256 x 128 */
        uint8_t *py = (uint8_t *)malloc((size_t)fw * fh), *pu = (uint8_t *)malloc((size_t)(fw / 2) * (fh / 2)),
                *pv = (uint8_t *)malloc((size_t)(fw / 2) * (fh / 2));
        for (int y = 0; y < fh; y++) for (int x = 0; x < fw; x++) py[y * fw + x] = (uint8_t)(x + y * 3);
        for (int cy = 0; cy < fh / 2; cy++) for (int cx = 0; cx < fw / 2; cx++) { pu[cy * (fw / 2) + cx] = (uint8_t)cx; pv[cy * (fw / 2) + cx] = (uint8_t)(cy * 2 + (cx >> 7)); }
        for (int full = 0; full < 2; full++) compare(py, fw, pu, fw / 2, pv, fw / 2, fw, fh, full, 0, 0, fw, fh, "sweep");
        free(py); free(pu); free(pv);
    }
    /* random pictures of several sizes (odd ones included) and regions */
    static const int sizes[][2] = { {480, 272}, {33, 17}, {1, 1}, {2, 3}, {64, 64}, {479, 271} };
    for (unsigned s = 0; s < sizeof sizes / sizeof sizes[0]; s++) {
        int fw = sizes[s][0], fh = sizes[s][1];
        int cw = (fw + 1) / 2, ch = (fh + 1) / 2;
        int yp = fw + 7, up = cw + 5, vp = cw + 9;   /* pitches with padding */
        uint8_t *py = (uint8_t *)malloc((size_t)yp * fh), *pu = (uint8_t *)malloc((size_t)up * ch), *pv = (uint8_t *)malloc((size_t)vp * ch);
        for (int i = 0; i < yp * fh; i++) py[i] = rnd();
        for (int i = 0; i < up * ch; i++) pu[i] = rnd();
        for (int i = 0; i < vp * ch; i++) pv[i] = rnd();
        for (int full = 0; full < 2; full++) {
            compare(py, yp, pu, up, pv, vp, fw, fh, full, 0, 0, fw, fh, "whole");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, 0, 0, 480, 272, "480x272");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, 1, 1, fw, fh, "odd origin");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, -3, -2, fw + 8, fh + 5, "hangs over");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, fw - 1, fh - 1, 9, 9, "corner");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, fw + 4, 2, 6, 6, "right of it");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, -20, 0, 6, 6, "left of it");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, 0, fh + 3, 6, 6, "below it");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, 3, 0, 1, 1, "one pixel");
            compare(py, yp, pu, up, pv, vp, fw, fh, full, 2, 1, 5, 0, "no rows");
        }
        free(py); free(pu); free(pv);
    }
    if (fails) { printf("test_avc_csc: %d failures\n", fails); return 1; }
    printf("test_avc_csc: ok\n");
    return 0;
}
