"""DM_VK_IMG_PARK_MB (vka_tex.c park_cap): a game whose dynamic resolution moves makes its targets again at another size nearly every frame, and the old sizes waited in the parked
list for a texture that never came back. The parked list's own code runs here over such a run of frames; no Vulkan."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
import hostcc

VKA = Path(__file__).resolve().parents[2] / 'gfx/vk_android'
TEX = (VKA / 'vka_tex.c').read_text(encoding='utf-8')


def cut(first, end):
    i = TEX.index(first)
    return TEX[i:TEX.index(end, i)]


CODE = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include "vka_texlimit.h"
typedef struct { uint8_t *mem; uint64_t bytes, last_frame, wr_frame; uint32_t wr_run; int gpu_owned, refs, gone, size; struct { uint64_t size; } L; } vka_img;
static int cap_mb, lines; static uint64_t now_frame, freed, g_ram_total = 11ull << 30;
static int env(const char *n, int d) { return !strcmp(n, "DM_VK_IMG_PARK_MB") ? cap_mb : d; }
#define VKA_ENV(n, d) env(n, d)
#define VLOG(...) (lines++)
#define vka_frame() now_frame
#define nvn_dirty_now() 0
#define nvn_dirty_protect(a, n) ((void)0)
#define nvn_dirty_span(a, n) 0
#define dm_guest_read_mapped(o, a, n) 1
static void unref_locked(vka_img *im) { assert(im->refs == 1); im->refs = 0; im->gone = 1; freed += im->bytes; }
enum { PARK_N = 256 };
static vka_img *live[16]; static vka_img **g_live = live; static int g_nlive;
PARK
enum { FRAMES = 400, FIXED = 10, MOVING = 22 };
static vka_img fixed[FIXED], moving[FRAMES + 2][MOVING];
// → the most the list held, in MiB; *refused: fixed targets the list did not take or gave up before they came back
static double run(int move_every, int *lost) {
    g_npark = g_npark_keep = 0; freed = 0; lines = 0; *lost = 0; uint64_t most = 0; int size = 0;
    for (int i = 0; i < FIXED; i++) fixed[i] = (vka_img){.bytes = 4 << 20, .refs = 1, .wr_run = 50, .wr_frame = 1, .last_frame = 1, .gpu_owned = 1, .mem = (uint8_t *)16};
    for (int s = 0; s < FRAMES + 2; s++) for (int i = 0; i < MOVING; i++) moving[s][i] = (vka_img){.bytes = 2 << 20, .refs = 1, .wr_run = 50, .wr_frame = 1, .last_frame = 1, .gpu_owned = 1, .mem = (uint8_t *)16};
    for (now_frame = 1; now_frame < FRAMES; now_frame++) {
        vka_img *m = moving[size];
        for (int i = 0; i < FIXED + MOVING; i++) { vka_img *im = i < FIXED ? &fixed[i] : &m[i - FIXED]; if (!im->gone) { im->refs = 0; if (!park_add(im)) unref_(im); } }
        uint64_t b = 0; for (int i = 0; i < g_npark; i++) b += g_park[i].im->bytes; if (b > most) most = b;
        if (now_frame % (uint64_t)move_every == 0) size++;   // the next frame's textures have another size
        m = moving[size];
        for (int i = 0; i < FIXED + MOVING; i++) {
            vka_img *im = i < FIXED ? &fixed[i] : &m[i - FIXED];
            if (im->gone) { ++*lost; *im = (vka_img){.bytes = im->bytes, .refs = 1, .wr_run = 50, .wr_frame = 1, .last_frame = 1, .gpu_owned = 1, .mem = (uint8_t *)16}; continue; }
            if (!im->refs) { assert(park_del(im)); im->refs = 1; }
        }
        park_expire(now_frame);
    }
    return most / 1048576.0;
}
int main(void) {
    int lost; double b;
    cap_mb = 0; b = run(1, &lost); printf("moving, no cap: %.0f MiB, %d made again\n", b, lost);
    assert(b > 450 && lines);                      // the list is full of sizes that are gone, and the log says so
    cap_mb = 128; b = run(1, &lost); printf("moving, cap 128: %.0f MiB, %d made again\n", b, lost);
    assert(b < 128 + 5 * 84 && b < 400 && !lost);  // the cap, and the last frames' own; the targets that do come back are taken again
    cap_mb = 0; b = run(1000, &lost); assert(b < 90 && !lost && !lines);      // a still resolution: nothing changes with the cap or without
    cap_mb = 64; b = run(1000, &lost); assert(b < 90 && !lost && !freed);     // and none of a frame's own targets goes for it, though they are over it
    cap_mb = 128;                                  // one kept for what was drawn once is not the cap's
    g_npark = g_npark_keep = 0; now_frame = 50;
    vka_img once = {.bytes = 200 << 20, .wr_frame = 10, .last_frame = 40, .wr_run = 1, .gpu_owned = 1, .mem = (uint8_t *)16}; assert(park_add(&once) && g_park[0].keep == 1);
    now_frame = 70; g_ram_total = 64ull << 30; park_expire(now_frame); assert(g_npark == 1 && !once.gone);
    // one drawn over goes before one parked longer whose storage is still its own; with room for both, neither goes
    for (int room = 0; room < 2; room++) {
        g_npark = g_npark_keep = g_nlive = 0; cap_mb = room ? 256 : 96; uint8_t *at = (uint8_t *)0x100000;
        vka_img mine = {.bytes = 60 << 20, .wr_frame = 100, .last_frame = 100, .wr_run = 50, .gpu_owned = 1, .mem = at, .L = {4096}}, old = mine, next = mine, young = mine;
        old.mem = young.mem = at + 65536; next.mem = at + 65536 + 2048; next.wr_frame = 104; next.refs = 1;
        live[g_nlive++] = &mine; live[g_nlive++] = &old; live[g_nlive++] = &next; live[g_nlive++] = &young;
        now_frame = 100; assert(park_add(&mine)); now_frame = 101; assert(park_add(&old));
        now_frame = 104; young.bytes = 1 << 20; assert(park_add(&young));   // (drawn over too, parked just now: not yet)
        park_expire(105); assert(!mine.gone && old.gone == !room && !young.gone);
    }
    return 0;
}
'''


class ParkCap(unittest.TestCase):
    def test_moving_resolution(self):
        src = '\n'.join([
            cut('static struct park_ent {', '\n'), cut('static uint64_t g_park_pressure;', '\n'), cut('static uint64_t g_park_once_bytes;', '\n'), cut('static int g_npark,', '\n'),
            cut('static int park_frames(void)', '// Its content is nowhere else'), cut('static int park_drawn_once(', 'static int mem_any_mapped('),
            cut('static void park_take(int i)', 'static void unref_locked'), cut('static int park_drop_locked(', '\n}\n') + '\n}\n',
            'static void unref_(vka_img *im) { im->refs = 1; unref_locked(im); }',
            cut('// 3DECKER-NX: which parked images another', 'static int park_once_stale('), cut('static void park_expire(uint64_t cur) {', '\n}\n') + '\n}\n'])
        with tempfile.TemporaryDirectory() as t:
            c = Path(t) / 'park.c'; exe = Path(t) / 'park'
            c.write_text(CODE.replace('PARK\nenum', src + '\nenum'), encoding='utf-8')
            hostcc.run(['cc', '-std=gnu11', '-Wno-unused-function', '-Wno-unused-variable', '-fsanitize=address,undefined', '-I', VKA, c, '-lm', '-o', exe], check=True)
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if os.environ.get('V'): print(r.stdout)


if __name__ == '__main__': unittest.main()
