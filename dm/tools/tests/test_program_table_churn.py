"""Xenoblade Chronicles 3: replacing programs grew the native heap even with a steady number of live programs."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

DM = Path(__file__).resolve().parents[2]


def section(path, start, end):
    source = path.read_text(encoding='utf-8')
    first = source.index(start)
    return source[first:source.index(end, first)]


# The Android platform header requires arm64. Compile just its map declarations and definitions, and the two Vulkan implementations without a driver.
PRELUDE = r'''
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include "nvn_progsnap.h"
#include "nvn_progkeys.h"
#include "vka_bind.h"
#define PLAT_FN
#define die(...) abort()
typedef struct vka_shader vka_shader;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
'''

MAIN = r'''
int main(void) {
    // Erythia Sea: 7,756 keys and 661 resolved programs at the fourth rest. The hour added 125 chunks of new program serials between rests 2 and 12.
    enum { KEYS = 7756, RESOLVED = 661, TURNOVER = 125 * PROG_SNAP_CHUNK };
    static prog_t programs[KEYS];
    plat_ptrmap_t *keys = plat_ptrmap_create();
    for (unsigned i = 0; i < KEYS; i++) {
        programs[i].serial = i + 1;
        plat_ptrmap_set(keys, nvn_pk_id(i + 1), programs + i);
        if (i < RESOLVED) vka_prog_put(i + 1, &(vka_progsh){.bad = i & 3});
    }
    printf("%zu %zu\n", keys->cap, g_prcap);
    for (unsigned i = 0; i < TURNOVER; i++) {
        prog_t p = {.serial = KEYS + i + 1};
        const void *id = nvn_pk_id(p.serial);
        plat_ptrmap_set(keys, id, &p);
        vka_prog_put(p.serial, &(vka_progsh){0});
        assert(plat_ptrmap_get(keys, id) == &p && pr_find(p.serial));
        mtl_prog_release(&p);
        plat_ptrmap_remove(keys, id);
        assert(!plat_ptrmap_get(keys, id) && !pr_find(p.serial));
    }
    assert(plat_ptrmap_list(keys, NULL, NULL, 0) == KEYS);
    for (unsigned i = 0; i < KEYS; i++) {
        assert(plat_ptrmap_get(keys, nvn_pk_id(i + 1)) == programs + i);
        if (i < RESOLVED) assert(pr_find(i + 1) && pr_find(i + 1)->ps.bad == (i & 3));
    }
    printf("%zu %zu\n", keys->cap, g_prcap);
    free(keys->k); free(keys->v); free(keys); free(g_pr);
}
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class ProgramTables(unittest.TestCase):
    def test_retired_serials_do_not_force_growth(self):
        plat = DM / 'host/plat'
        maps = section(plat / 'plat.h', 'typedef struct plat_ptrmap ', '\n\n')
        maps += '\n' + section(plat / 'plat_android.c', 'struct plat_ptrmap {', '// ---- Guest thread slots')
        for engine in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as tmp:
                vk = DM / 'gfx' / engine
                shader = vk / 'vka_shader.c'
                source = Path(tmp) / 'tables.c'
                binary = Path(tmp) / 'tables'
                source.write_text('\n'.join((PRELUDE, maps,
                    section(vk / 'vka.h', 'typedef struct { vka_shader *sh[VKA_NSTAGE]; unsigned bad;', '\n'),
                    section(shader, 'static size_t hslot(', '\n'),
                    section(shader, 'typedef struct { uint64_t serial; vka_progsh ps; } prent;', '\n}\n// PEANUTS') + '\n}',
                    MAIN)), encoding='utf-8')
                subprocess.run(['cc', '-std=c11', '-O1', '-pthread', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                                '-I', str(vk), '-I', str(DM / 'gfx/nvn'), '-I', str(DM / 'gfx/nvn/include'), str(source), '-o', str(binary)], check=True)
                before, after = subprocess.check_output([str(binary)], text=True, env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0')).splitlines()
                self.assertEqual(before, after, 'capacities of the key and resolved-program tables changed')


if __name__ == '__main__':
    unittest.main()
