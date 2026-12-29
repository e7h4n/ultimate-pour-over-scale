// SPDX-License-Identifier: Apache-2.0
#include <stdio.h>
#include <assert.h>
#ifdef NDEBUG
#error The host tools require checked I/O and assertions.
#endif
#include <stdlib.h>
#include <zlib.h>
#define P4_LINK_PIXEL(f, x, y) ((f) + ((y) * 240 + (x) + 24) * 3)
#include "motion.h"
_Alignas(4) static uint8_t fb[W * 240 * 3], wire[MAX_WIRE];
_Alignas(4) static uint8_t raw[COUNT][MAX_SCENE];
static Scene scenes[COUNT];
static void draw(int c, int t)
{
    Picture p;
    position(&p, &scenes[c], t);
    render(&p, fb, 0, 2);
    render(&p, fb, 1, 2);
}

static uint32_t check(int c, int t, FILE *file)
{
    draw(c, t);
    uint32_t crc = 0;
    for (int x = 0; x < W; x++) {
        uint8_t *d = P4_LINK_PIXEL(fb, 0, x);
        for (int j = 0; j < 72; j++) {
            assert(d[j - 72] == 0x7d);
            assert(d[ROW + j] == 0x7d);
        }
        if (!t) {
            for (int j = 0; j < ROW; j++) {
                assert(!d[j]);
            }
        }
        if (file) {
            assert(fwrite(d, 1, ROW, file) == ROW);
        }
        crc = crc32(crc, d, ROW);
    }
    return crc;
}

int main(int argc, char **argv)
{
    memset(fb, 0x7d, sizeof fb);
    FILE *f = fopen("layers.dat", "rb");
    assert(f);
    for (int i = 0; i < COUNT; i++) {
        uint32_t h[4];
        assert(fread(h, 4, 4, f) == 4 && h[0] == (unsigned)i && h[1] < MAX_WIRE && h[2] < MAX_SCENE);
        assert(fread(wire, 1, h[1], f) == h[1]);
        unsigned long n = h[2];
        assert(uncompress(raw[i], &n, wire, h[1]) == Z_OK && n == h[2] && crc32(0, raw[i], n) == h[3]);
        assert(bind_scene(&scenes[i], raw[i], n));
    }
    assert(fgetc(f) == EOF && feof(f));
    fclose(f);
    if (argc > 1 && (!strcmp(argv[1], "video") || !strcmp(argv[1], "all"))) {
        int count = !strcmp(argv[1], "video") ? 2 : COUNT;
        for (int j = 0; j < count; j++) {
            int i = (9 + j) % COUNT;
            for (int t = 0; t < ENTER + REST + EXIT; t += 20) {
                int p = t < ENTER ? t : t < ENTER + REST ? ENTER : (ENTER + REST + EXIT - t) * ENTER / EXIT;
                check(i, p, stdout);
            }
            for (int blank = 0; blank < 4; blank++) {
                check(i, 0, stdout);
            }
        }
        return 0;
    }
    for (int i = 0; i < COUNT; i++) {
        FILE *o = NULL;
        if (i == 9) {
            o = fopen("alo-after.bgr", "wb");
            assert(o);
        }
        uint32_t end = check(i, ENTER, o);
        if (o) {
            assert(fclose(o) == 0);
        }
        uint32_t black = check(i, 0, 0);
        assert(check(i, ENTER - 1, 0) == end);
        int fwd = 0, back = 0;
        uint32_t last = black;
        for (int t = 0; t < ENTER; t += 17) {
            uint32_t v = check(i, t, 0);
            fwd += v != last;
            last = v;
        }
        assert(check(i, ENTER, 0) == end);
        last = end;
        for (int t = 0; t < EXIT; t += 17) {
            uint32_t v = check(i, ENTER - ENTER * t / EXIT, 0);
            back += v != last;
            last = v;
        }
        assert(check(i, 0, 0) == black && fwd > 86 && back > 59);
        fprintf(stderr, "%d entry=%d exit=%d\n", i, fwd, back);
        printf("%d %08x %08x\n", i, end, black);
    }
}
