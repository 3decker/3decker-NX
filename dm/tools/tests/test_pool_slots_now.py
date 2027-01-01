"""3DECKER-NX (after peanuts-native #3845 by ayahak2): DM_VK_POOL_FB_NOW. The pool slots of a texture are written as its image is made, not after shaders read zeros through them: the
replay's own pfb_slots_now (vka_tex.c, both engines) with test_pool_slot_retire.py's stand-ins for Vulkan and the game's threads."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    from . import test_pool_slot_retire as base
except ImportError:
    import test_pool_slot_retire as base

REPO = base.REPO
MAIN = r'''
#define CHECK(c) do { if (!(c)) { printf("line %d: %s\n", __LINE__, #c); return 1; } } while (0)
static vka_img *made(int id) { vka_img *im = vka_tex_get(&T[id], 0); pfb_slots_now(T[id].serial, im); return im; }   // vka_tex_get makes the image, then calls it
static void gone(int id) { smap_ent *e = map_get(T[id].serial); vka_img *im = e->im; map_del(T[id].serial); im->refs = 1; unref_locked(im); }
static void new_tex(int id, int img, pool_t *p) { static uint64_t s; T[id] = (tex_t){.serial = ++s, .mem = &T[id], .pool = p}; reg(id, &T[id], img); if (!img && MODE >= 2) vkpr_add(&g_pfb_tgt, s, id); }   // treg
static void gone_meanwhile(void) { meanwhile = NULL; gone(7); }
static void other_meanwhile(void) { static pool_t q = {1}; meanwhile = NULL; new_tex(8, 0, &q); }
int main(void) {
    static pool_t P = {1}, D = {1}; g_pfb_st = calloc(TREG_GPU, 1);
    for (int i = 1; i <= 9; i++) new_tex(i, i == 3, i == 9 ? &D : &P);
    prepare(0); for (int i = 1; i <= 9; i++) CHECK(!GPU[0][i]);   // no image yet: every slot null
    g_pfb_st[1] |= PFB_NULL; vka_img *a = made(1);
    CHECK(GPU[0][1] == (MODE >= 2 ? vw(a) : 0) && !(g_pfb_st[1] & PFB_NULL) == (MODE >= 2));   // never read yet: at once with 2, else null for what follows in this submission
    vkpr_add(&g_pfb_ids, T[2].serial, 2); vka_img *b = made(2); CHECK(GPU[0][2] == (MODE ? vw(b) : 0));   // read before: with 1 too
    vkpr_add(&g_pfb_ids, T[3].serial, 3); made(3); CHECK(!GPU[0][3] && !GPU[2][3]);   // a shader image's ID is another table
    vkpr_add(&g_pfb_ids, T[4].serial, 4); new_tex(4, 0, &P); tex_t old = {.serial = T[4].serial - 6, .pool = &P}; { vka_img *o = vka_tex_get(&old, 0); pfb_slots_now(old.serial, o); } CHECK(!GPU[0][4]);   // the ID is another texture's now
    vkpr_add(&g_pfb_ids, T[5].serial, 5); vkpr_add(&g_pfb_ids, T[5].serial, 6); T[6] = T[5]; reg(6, &T[6], 0); vka_img *c = made(5); CHECK(GPU[0][5] == (MODE ? vw(c) : 0) && GPU[0][6] == GPU[0][5]);   // two IDs of one texture
    vkpr_add(&g_pfb_ids, T[7].serial, 7); meanwhile = MODE ? gone_meanwhile : NULL; made(7); CHECK(!GPU[0][7]);   // gone while the lock was let go
    vkpr_add(&g_pfb_ids, T[8].serial, 8); meanwhile = MODE ? other_meanwhile : NULL; made(8); CHECK(!GPU[0][8]);   // its ID registered again then
    vkpr_add(&g_pfb_ids, T[9].serial, 9); D.gen++; made(9); CHECK(!GPU[0][9]);   // its pool finalized
    for (int i = 0; i < g_nlive; i++) CHECK(!g_live[i]->holds);
    agree(); prepare(0); agree(); CHECK(GPU[0][1] == (MODE >= 2 ? vw(a) : 0) && GPU[0][2] == (MODE ? vw(b) : 0));   // the next submission changes nothing: a slot left null stays so
    for (int i = 1; i <= 2; i++) { g_pfb_st[i] |= PFB_WANT; dirty(&g_tdirty, &g_ntd, &g_tdcap, &g_tdflag, TREG_GPU, i); }   // until the report of a read of zeros (pfb_hit)
    prepare(0); agree(); CHECK(GPU[0][1] == vw(a) && GPU[0][2] == vw(b));
    // evicted once the GPU is done and drawn again: the new image's view at once
    complete(g_last); gone(2); vka_img *b2 = made(2); CHECK(!MODE || GPU[0][2] == vw(b2)); agree();
    puts("ok"); return 0;
}
'''


def program(engine, mode):
    s = (REPO / 'dm/gfx' / engine / 'vka_tex.c').read_text(encoding='utf-8')
    tables = s[s.index('#include "vka_poolread.h"'):]
    tables = ''.join(l + '\n' for l in tables.split('\n')[:3])
    now = base.cut(s, 'static void pfb_slots_now(uint64_t serial, vka_img *im) {').replace('V.dev', '0')
    assert 'pfb_slots_now(t->serial, im);' in base.cut(s, 'vka_img *vka_tex_get(const tex_t *t, VkCommandBuffer cb) {'), 'vka_tex_get calls it'
    return (base.program(engine).replace('int main(int argc', 'int base_main(int argc') +
            f'enum {{ MODE = {mode} }}; static _Atomic int g_pfb = 1; static int pfb_now(void) {{ return MODE; }}\n' + tables + now + MAIN)


class PoolSlotsNow(unittest.TestCase):
    def test_slots_are_written_as_the_image_is_made(self):
        cc = shutil.which('cc') or shutil.which('gcc')
        if not cc:
            raise unittest.SkipTest('needs a C compiler')
        for engine in ('vk_android', 'vk_android_mali'):
            for mode in (0, 1, 2):
                with self.subTest(engine, mode=mode), tempfile.TemporaryDirectory() as tmp:
                    c, x = Path(tmp) / 't.c', Path(tmp) / 't'
                    c.write_text(program(engine, mode), encoding='utf-8', newline='')
                    b = subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-pthread', '-DRETIRE=0', '-DVKA_GROW_RED(w,n,s)=((void)0)',
                                        '-include', 'vka_grow.h', '-I', str(REPO / 'dm/gfx' / engine), str(c), '-o', str(x)], capture_output=True, text=True)
                    self.assertEqual(b.returncode, 0, b.stderr[:6000])
                    r = subprocess.run([str(x)], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                    self.assertEqual((r.returncode, r.stdout), (0, 'ok\n'), r.stdout + r.stderr[:4000])

    def test_off_by_default_and_one_table_in_both_engines(self):
        h = [(REPO / 'dm/gfx' / e / 'vka_poolread.h').read_bytes() for e in ('vk_android', 'vk_android_mali')]
        self.assertEqual(h[0], h[1])
        for e in ('vk_android', 'vk_android_mali'):
            self.assertIn('VKA_ENV("DM_VK_POOL_FB_NOW", 0)', (REPO / 'dm/gfx' / e / 'vka_tex.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
