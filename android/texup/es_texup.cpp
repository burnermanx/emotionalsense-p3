// es_texup: the Android texture upscaler (round 41d). A small program, run by the app as a separate process
// (it ships as libes_texup.so in jniLibs, like the other tools): every PNG of <in dir> that <out dir> does not
// have goes through an ncnn model (realesr-animevideov3 x4, BSD-3-Clause) on the CPU and is written 4x bigger.
// Same recipe as texpack/make_tex_pack.py on the PC (bleed the colour of transparent texels from the visible
// ones, pad 8 px by reflection, colour through the model, alpha as a grey picture through the model, join with
// no division), so a pack made here and one made there agree.
//
//   es_texup <model.param> <model.bin> <in dir> <out dir> [threads]
//
// Prints "<done>/<total> <name> <ms>" per texture, "FAIL <name>" when one fails, "END <done> <failed>" last.
// Resumable (a finished file is skipped; output is written to .part and renamed). Reads PNG with the toolkit's
// own reader (psprecomp/src/tex_png.c), writes it with zlib.
#include <ncnn/net.h>

#include <dirent.h>
#include <sys/stat.h>
#include <zlib.h>

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

extern "C" int psp_tex_png_read(const char *path, uint32_t **rgba, int *w, int *h);

static const int CTX = 8;       // reflected border, source px
static const int SCALE = 4;
static const int ALPHA_FLOOR = 4;

static ncnn::Net g_net;

static bool write_png(const std::string &path, const uint8_t *rgba, int w, int h) {
    size_t stride = (size_t)w * 4 + 1;
    std::vector<uint8_t> raw(stride * h);
    for (int y = 0; y < h; y++) {
        raw[y * stride] = 0;
        memcpy(&raw[y * stride + 1], rgba + (size_t)y * w * 4, (size_t)w * 4);
    }
    uLongf zn = compressBound(raw.size());
    std::vector<uint8_t> z(zn);
    if (compress2(z.data(), &zn, raw.data(), raw.size(), 6) != Z_OK) return false;
    FILE *f = fopen(path.c_str(), "wb");
    if (!f) return false;
    auto be32 = [](uint8_t *p, uint32_t v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; };
    auto chunk = [&](const char *type, const uint8_t *d, uint32_t n) {
        uint8_t hd[8];
        be32(hd, n);
        memcpy(hd + 4, type, 4);
        fwrite(hd, 1, 8, f);
        uLong c = crc32(0, (const Bytef *)type, 4);
        if (n) { fwrite(d, 1, n, f); c = crc32(c, d, n); }
        uint8_t t[4];
        be32(t, (uint32_t)c);
        fwrite(t, 1, 4, f);
    };
    static const uint8_t sig[8] = {0x89, 'P', 'N', 'G', 0x0D, 0x0A, 0x1A, 0x0A};
    fwrite(sig, 1, 8, f);
    uint8_t ih[13];
    be32(ih, w); be32(ih + 4, h);
    ih[8] = 8; ih[9] = 6; ih[10] = ih[11] = ih[12] = 0;
    chunk("IHDR", ih, 13);
    chunk("IDAT", z.data(), (uint32_t)zn);
    chunk("IEND", nullptr, 0);
    return fclose(f) == 0;
}

static int reflect(int i, int n) {   // numpy "symmetric" padding index
    int m = ((i % (2 * n)) + 2 * n) % (2 * n);
    return m >= n ? 2 * n - 1 - m : m;
}

// rgb: w*h*3 uint8 -> (w*4)*(h*4)*3 uint8
static bool run_model(const std::vector<uint8_t> &rgb, int w, int h, std::vector<uint8_t> &out) {
    int pw = w + 2 * CTX, ph = h + 2 * CTX;
    std::vector<uint8_t> pad((size_t)pw * ph * 3);
    for (int y = 0; y < ph; y++) {
        int sy = reflect(y - CTX, h);
        for (int x = 0; x < pw; x++) {
            int sx = reflect(x - CTX, w);
            memcpy(&pad[((size_t)y * pw + x) * 3], &rgb[((size_t)sy * w + sx) * 3], 3);
        }
    }
    ncnn::Mat in = ncnn::Mat::from_pixels(pad.data(), ncnn::Mat::PIXEL_RGB, pw, ph);
    const float norm[3] = {1 / 255.f, 1 / 255.f, 1 / 255.f};
    in.substract_mean_normalize(nullptr, norm);
    ncnn::Extractor ex = g_net.create_extractor();
    ex.input("data", in);
    ncnn::Mat o;
    if (ex.extract("output", o) != 0 || o.w != pw * SCALE || o.h != ph * SCALE || o.c != 3) return false;
    int ow = w * SCALE, oh = h * SCALE;
    out.assign((size_t)ow * oh * 3, 0);
    for (int c = 0; c < 3; c++) {
        for (int y = 0; y < oh; y++) {
            const float *row = o.channel(c).row(y + CTX * SCALE) + CTX * SCALE;
            for (int x = 0; x < ow; x++) {
                float v = std::min(1.f, std::max(0.f, row[x]));
                out[((size_t)y * ow + x) * 3 + c] = (uint8_t)(v * 255.f + 0.5f);
            }
        }
    }
    return true;
}

// colour of transparent texels filled in from the nearest visible ones (24 rounds of 3x3 averaging)
static void bleed(std::vector<float> &col, std::vector<uint8_t> &known, int w, int h) {
    std::vector<float> nc = col;
    std::vector<uint8_t> nk = known;
    for (int it = 0; it < 24; it++) {
        bool all = true;
        for (size_t i = 0; i < known.size(); i++) if (!known[i]) { all = false; break; }
        if (all) break;
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++) {
                size_t i = (size_t)y * w + x;
                if (known[i]) continue;
                float acc[3] = {0, 0, 0};
                int cnt = 0;
                for (int dy = -1; dy <= 1; dy++)
                    for (int dx = -1; dx <= 1; dx++) {
                        int yy = y + dy, xx = x + dx;
                        if ((!dy && !dx) || yy < 0 || yy >= h || xx < 0 || xx >= w) continue;
                        size_t j = (size_t)yy * w + xx;
                        if (!known[j]) continue;
                        for (int c = 0; c < 3; c++) acc[c] += col[j * 3 + c];
                        cnt++;
                    }
                if (cnt) {
                    for (int c = 0; c < 3; c++) nc[i * 3 + c] = acc[c] / cnt;
                    nk[i] = 1;
                }
            }
        col = nc;
        known = nk;
    }
    for (size_t i = 0; i < known.size(); i++)
        if (!known[i]) col[i * 3] = col[i * 3 + 1] = col[i * 3 + 2] = 0;
}

static bool upscale_one(const std::string &in, const std::string &out) {
    uint32_t *px = nullptr;
    int w = 0, h = 0;
    if (psp_tex_png_read(in.c_str(), &px, &w, &h) != 0 || !px) return false;
    const uint8_t *rgba = (const uint8_t *)px;
    size_t n = (size_t)w * h;
    uint8_t amin = 255;
    for (size_t i = 0; i < n; i++) amin = std::min(amin, rgba[i * 4 + 3]);
    std::vector<uint8_t> col(n * 3), alpha;
    if (amin == 255) {
        for (size_t i = 0; i < n; i++) memcpy(&col[i * 3], rgba + i * 4, 3);
    } else {
        std::vector<float> fc(n * 3);
        std::vector<uint8_t> known(n);
        alpha.resize(n);
        for (size_t i = 0; i < n; i++) {
            alpha[i] = rgba[i * 4 + 3];
            known[i] = alpha[i] > 0;
            for (int c = 0; c < 3; c++) fc[i * 3 + c] = known[i] ? rgba[i * 4 + c] : 0.f;
        }
        bleed(fc, known, w, h);
        for (size_t i = 0; i < n * 3; i++) col[i] = (uint8_t)(fc[i] + 0.5f);
    }
    free(px);
    std::vector<uint8_t> up;
    if (!run_model(col, w, h, up)) return false;
    int ow = w * SCALE, oh = h * SCALE;
    std::vector<uint8_t> a_up;
    if (!alpha.empty()) {
        std::vector<uint8_t> g(n * 3);
        for (size_t i = 0; i < n; i++) g[i * 3] = g[i * 3 + 1] = g[i * 3 + 2] = alpha[i];
        std::vector<uint8_t> gu;
        if (!run_model(g, w, h, gu)) return false;
        a_up.resize((size_t)ow * oh);
        for (size_t i = 0; i < a_up.size(); i++) {
            float m = (gu[i * 3] + gu[i * 3 + 1] + gu[i * 3 + 2]) / 3.f;   // the PC takes the mean of the channels
            a_up[i] = m < ALPHA_FLOOR ? 0 : (uint8_t)m;
        }
    }
    std::vector<uint8_t> o((size_t)ow * oh * 4);
    for (size_t i = 0; i < (size_t)ow * oh; i++) {
        memcpy(&o[i * 4], &up[i * 3], 3);
        o[i * 4 + 3] = a_up.empty() ? 255 : a_up[i];
    }
    std::string part = out + ".part";
    if (!write_png(part, o.data(), ow, oh)) { remove(part.c_str()); return false; }
    return rename(part.c_str(), out.c_str()) == 0;
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: es_texup <model.param> <model.bin> <in dir> <out dir> [threads]\n");
        return 2;
    }
    g_net.opt.use_vulkan_compute = false;     // measured on the Zenfone: the CPU is faster than the Adreno 512 here
    g_net.opt.num_threads = argc > 5 ? atoi(argv[5]) : 4;
    if (g_net.load_param(argv[1]) || g_net.load_model(argv[2])) {
        fprintf(stderr, "cannot load the model\n");
        return 3;
    }
    std::string in = argv[3], out = argv[4];
    mkdir(out.c_str(), 0700);
    std::vector<std::string> names;
    if (DIR *d = opendir(in.c_str())) {
        while (dirent *e = readdir(d)) {
            std::string n = e->d_name;
            if (n.size() > 4 && n.compare(n.size() - 4, 4, ".png") == 0) names.push_back(n);
        }
        closedir(d);
    }
    std::sort(names.begin(), names.end());
    std::vector<std::string> todo;
    for (auto &n : names) {
        struct stat st;
        if (stat((out + "/" + n).c_str(), &st) != 0) todo.push_back(n);
    }
    int done = 0, failed = 0;
    for (auto &n : todo) {
        auto t0 = std::chrono::steady_clock::now();
        if (upscale_one(in + "/" + n, out + "/" + n)) {
            done++;
            printf("%d/%zu %s %.0f\n", done + failed, todo.size(), n.c_str(),
                   std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count());
        } else {
            failed++;
            printf("FAIL %s\n", n.c_str());
        }
        fflush(stdout);
    }
    printf("END %d %d\n", done, failed);
    return failed ? 1 : 0;
}
