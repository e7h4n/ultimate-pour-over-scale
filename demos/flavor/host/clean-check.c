// SPDX-License-Identifier: Apache-2.0
#include <stdio.h>
#include <assert.h>
#ifdef NDEBUG
#error The host tools require checked I/O and assertions.
#endif
#include <stdlib.h>
#include <zlib.h>
#include "painting.h"
enum { N = H * W };
static unsigned char p[N][3], visited[N];
static int flood[N];
static int lit(int n)
{
    return p[n][0] >= 24 || p[n][1] >= 24 || p[n][2] >= 24;
}

static int measure(const char *name)
{
    gzFile f = gzopen(name, "rb");
    assert(f && gzread(f, p, sizeof p) == sizeof p);
    assert(gzgetc(f) == -1 && gzeof(f));
    assert(gzclose(f) == Z_OK);
    int stray = 0, points = 0, low = 0, area = 0;
    for (int k = 0; k < N; k++) {
        visited[k] = 0;
    }
    for (int m = TITLE_W * H; m < N; m++) {
        if (!p[m][0] && !p[m][1] && !p[m][2]) {
            continue;
        }
        if (!lit(m)) {
            low++;
            continue;
        }
        area++;
        if (visited[m]) {
            continue;
        }
        flood[0] = m;
        visited[m] = 1;
        int size = 1;
        for (int pos = 0; pos < size; pos++) {
            int x = flood[pos] / H, y = flood[pos] % H;
            for (int dx = -1; dx <= 1; dx++) {
                for (int dy = -1; dy <= 1; dy++) {
                    if (x + dx < TITLE_W || x + dx >= W || y + dy < 0 || y + dy >= H) {
                        continue;
                    }
                    int q = (x + dx) * H + y + dy;
                    if (!visited[q] && lit(q)) {
                        visited[q] = 1;
                        flood[size++] = q;
                    }
                }
            }
        }
        if (size <= 4) {
            stray++;
            points += size;
        }
    }
    printf("%s: isolated 1..4 pixels (max rgb>=24) groups=%d points=%d lit=%d dark nonzero=%d\n", name, stray,
           points, area, low);
    return stray;
}

int main(void)
{
    int before = measure("../assets/alo-before.bgr.gz");
    int after = measure("alo-after.bgr");
    return before == 121 && after <= 2 ? EXIT_SUCCESS : EXIT_FAILURE;
}
