// SPDX-License-Identifier: MIT
// (from Alpine 2.0.840, for mkw_map.h with guarded reads)
// mkw_map.h: the map and the racers' icons found among nn::ui2d panes, and where they are on the map
#include "../android/mkw_map.h"
#include <assert.h>
#include <stdio.h>
typedef struct { _Alignas(16) unsigned char b[0x100]; } pane;
static uint64_t mk(pane *p, const char *n, pane *up, float x, float y, float w, float h) {
    memset(p, 0, sizeof *p); uint64_t a = (uint64_t)(uintptr_t)p, u = (uint64_t)(uintptr_t)up; memcpy(p->b + 0x18, &u, 8);
    float g[12] = {1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, 0}, s[2] = {w, h}; memcpy(p->b + 0x50, s, 8); memcpy(p->b + 0x70, g, 48); strncpy((char *)p->b + 0xb0, n, 24); return a;
}
static uint64_t gone;   // the pane that went away: not to be read
static int rd(uint64_t a, void *o, size_t n) { if (a < 0x10000 || (gone && a + n > gone && a < gone + 0x100)) return -1; memcpy(o, (void *)(uintptr_t)a, n); return 0; }
static int drawn(mkm_state *s, uint64_t p, uint64_t now) { mkm_node n; assert(mkm_get(p, rd, &n)); return mkm_pane(s, &n, rd, now); }
int main(void) {
    static mkm_state s; pane r, in, sun, map, l, r1, a1, p1, r2, a2, p2, hr, hn, hp, r3, i3, p3; float o[MKM_HEAD + 6 * MKM_ICONS]; const uint64_t MS = 1000000;
    mk(&r, "RootPane", NULL, 0, 0, 1920, 1080); mk(&in, "N_InOut_00", &r, 0, 0, 30, 40); mk(&sun, "N_SunLight_00", &in, 0, 0, 30, 40);
    uint64_t m = mk(&map, "P_Map_00", &sun, 744.2f, -63.7f, 391.5f, 316.7f);
    mk(&l, "L_Icon_00", NULL, 0, 0, 30, 40);
    mk(&r1, "RootPane", &l, 0, 0, 1920, 1080); mk(&a1, "N_All_00", &r1, 744.2f, -63.7f, 30, 40); uint64_t c1 = mk(&p1, "P_Chara_00", &a1, 744.2f, -63.7f, 40, 40);
    mk(&r2, "RootPane", &l, 0, 0, 1920, 1080); mk(&a2, "N_All_00", &r2, 548.45f, 94.65f, 30, 40); uint64_t c2 = mk(&p2, "P_Chara_00", &a2, 548.45f, 94.65f, 30, 30);
    mk(&hr, "RootPane", NULL, 0, 0, 1920, 1080); mk(&hn, "N_Root", &hr, 0, 0, 30, 40); uint64_t hud = mk(&hp, "P_Num_00", &hn, 760, -80, 50, 50);
    mk(&r3, "RootPane", &l, 0, 0, 1920, 1080); mk(&i3, "N_Root_00", &r3, 800, 0, 30, 40); uint64_t shell = mk(&p3, "P_Item_00", &i3, 800, 0, 30, 30);
    assert(drawn(&s, c1, 1 * MS) == 0);                       // no map yet
    uint64_t t = 1000 * MS;
    assert(drawn(&s, m, t) == 1 && drawn(&s, c2, t) == 2 && drawn(&s, c1, t) == 2 && drawn(&s, hud, t) == 0 && drawn(&s, shell, t) == 2);
    drawn(&s, m, t + 5 * MS); int n = mkm_read(&s, t + 10 * MS, o, (int)(sizeof o / sizeof *o)); assert(n == MKM_HEAD + 18 && o[0] == MKM_RACE && o[5] == 3);
    assert(fabsf(o[1] - (744.2f - 195.75f + 960) / 1920) < 1e-4 && fabsf(o[3] - 391.5f / 1920) < 1e-4);
    int mid = 0, corner = 0, item = 0;
    for (int i = 0; i < 3; i++) { float *q = o + MKM_HEAD + 6 * i; if (q[1]) item++; else if (fabsf(q[2] - .5f) < 1e-3 && fabsf(q[3] - .5f) < 1e-3) { mid++; assert(q[5] == 1 && q[4] > .12f); } else if (fabsf(q[2]) < 1e-3 && fabsf(q[3]) < 1e-3) { corner++; assert(q[5] == 0); } }
    assert(mid == 1 && corner == 1 && item == 1);
    drawn(&s, m, t + 300 * MS); drawn(&s, c1, t + 300 * MS); drawn(&s, m, t + 301 * MS); mkm_read(&s, t + 301 * MS, o, 300); assert(o[5] == 1);   // the others are gone
    assert(mkm_read(&s, t + 900 * MS, o, 300) == MKM_HEAD && o[0] == 0);   // the map is no longer drawn
    assert(fabsf(s.m[0] - 1) < 1e-5 && s.m[1] == 0 && s.m[2] == 0 && fabsf(s.m[3] - 1) < 1e-5);
    {   // turned a quarter anticlockwise: the picture's right edge is at the top, its bottom edge at the right
        mk(&map, "P_Map_00", &sun, 700, 0, 388, 303); float q[12] = {0, -.9f, 0, 700, .9f, 0, 0, 0, 0, 0, 1, 0}; memcpy(map.b + 0x70, q, 48); assert(drawn(&s, m, t + 900 * MS) == 1);
        assert(fabsf(s.x1 - s.x0 - 303 * .9f) < .01f && fabsf(s.y1 - s.y0 - 388 * .9f) < .01f && fabsf(s.m[0]) < 1e-5 && fabsf(s.m[1] - 1) < 1e-5 && fabsf(s.m[2] + 1) < 1e-5 && fabsf(s.m[3]) < 1e-5);
    }
    // a parent that went away: no icon, and no read of it
    mk(&map, "P_Map_00", &sun, 744.2f, -63.7f, 391.5f, 316.7f); assert(drawn(&s, m, t + 950 * MS) == 1 && drawn(&s, c1, t + 950 * MS) == 2);
    gone = (uint64_t)(uintptr_t)&a1; assert(drawn(&s, c1, t + 951 * MS) == 0); gone = 0;
    uint64_t wild = 0x123456789abcdef1ull; memcpy(p1.b + 0x18, &wild, 8); assert(drawn(&s, c1, t + 951 * MS) == 0); mk(&p1, "P_Chara_00", &a1, 744.2f, -63.7f, 40, 40);
    // free roam: the icon's top pane stays at the origin
    uint64_t rm = mk(&map, "P_SubMonitor_00", &in, 750, -330, 300, 300); mk(&a1, "N_All_00", &r1, 0, 0, 30, 40); mk(&p1, "P_Chara_00", &a1, 750, -330, 60, 60);
    t = 5000 * MS; assert(drawn(&s, rm, t) == 1 && drawn(&s, c1, t) == 2 && drawn(&s, rm, t) == 1); mkm_read(&s, t, o, 300); assert(o[0] == MKM_ROAM && o[5] == 1 && fabsf(o[12] - .5f) < 1e-3);
    uint64_t whole = mk(&map, "P_Map_00", &r, 0, 0, 1920, 1080); assert(drawn(&s, whole, t) == 0 && s.mode == MKM_ROAM);   // the course menu's picture
    float bad = NAN; memcpy(p1.b + 0x7c, &bad, 4); assert(drawn(&s, c1, t) == 0);
    {   // one layout drawn for every racer in turn, moved in between: 24 racers, the player's (with the arrow) first, two of them the same character; and a shell of a layout of its own
        static mkm_state z; pane R, A, B, D, I, Q, S;
        mk(&map, "P_Map_00", &sun, 700, 0, 300, 400); mk(&R, "RootPane", NULL, 0, 0, 1920, 1080); mk(&Q, "RootPane", NULL, 0, 0, 1920, 1080);
        for (int f = 0; f < 5; f++) {
            uint64_t at = (9000 + 20 * f) * MS; assert(drawn(&z, m, at) == 1);
            for (int i = 0; i < 24; i++) {
                float x = 580 + 10 * i + f, y = -150 + 12 * ((i + f) % 24); mk(&A, "N_All_00", &R, x, y, 30, 40); mk(&B, "N_BigSmall_00", &A, x, y, 30, 40);
                if (!i) assert(drawn(&z, mk(&D, "P_Bearing_00", &B, x, y, 80, 80), at) == 2);
                assert(drawn(&z, mk(&I, "P_Icon_00", &B, x, y, 67, 67), at) == 2); snprintf(mkm_last(&z)->face, 48, "MapIcon_Driver_%d_00", i == 23 ? 22 : i);
            }
            mk(&A, "N_All_00", &Q, 700, 0, 30, 40); assert(drawn(&z, mk(&S, "P_glow_00", &A, 700, 0, 40, 40), at) == 2 && drawn(&z, mk(&I, "P_Icon_00", &A, 700, 0, 40, 40), at) == 2);
            assert(z.ncur == 25);
        }
        assert(drawn(&z, m, 9100 * MS) == 1 && z.most == 25); mkm_read(&z, 9101 * MS, o, MKM_HEAD + 6 * MKM_ICONS); assert(o[5] == 25);   // each kept its place through the frames: none twice
        int you = 0, it = 0; for (int i = 0; i < 25; i++) { float *q = o + MKM_HEAD + 6 * i; int k = (int)q[0]; you += q[1] == MKM_YOU; it += q[1] == MKM_ITEM; if (q[1] == MKM_YOU) assert(!strcmp(z.ic[k].face, "MapIcon_Driver_0_00")); }
        assert(you == 1 && it == 1);
        // two in the same spot are two; a face that changes (a Bullet Bill) keeps its place
        int was = -1; for (int i = 0; i < MKM_ICONS; i++) if (z.ic[i].kind == MKM_YOU) was = i;
        mk(&A, "N_All_00", &R, 584, -102, 30, 40); mk(&B, "N_BigSmall_00", &A, 584, -102, 30, 40);
        for (int i = 0; i < 2; i++) { if (!i) drawn(&z, mk(&D, "P_Bearing_00", &B, 584, -102, 80, 80), 9110 * MS); drawn(&z, mk(&I, "P_Icon_00", &B, 584, -102, 67, 67), 9110 * MS); snprintf(mkm_last(&z)->face, 48, i ? "MapIcon_Driver_4_00" : "MapIcon_Item_Killer_00"); }
        assert(z.ncur == 2); drawn(&z, m, 9120 * MS); assert(z.ic[was].kind == MKM_YOU && !strcmp(z.ic[was].face, "MapIcon_Item_Killer_00"));
    }
    puts("mkw map: panes, places, order, modes passed"); return 0;
}
