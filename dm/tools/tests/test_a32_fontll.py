"""3DECKER-NX: the host functions a 32-bit game calls by name. Rune Factory 4 Special stopped at nn::fontll::ScalableFontEngine::GetError: the host declared every
member of the font engine with eight parameters, and the bridge (dm/host/a32/a32_bridge.c) makes a call only when the name and the declaration agree.

Names: the plan of every HLE_FORCE function of the host, spelled as a 32-bit game spells it; one the bridge refuses stops the game that calls it, so a new one has
to be known here. FontEngine: the calls of hle_fontll.c through the real bridge, with the SDK's engine played by the test."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import hostcc
from test_font_engine_tables import HLE_H

REPO = Path(__file__).resolve().parents[3]
A32 = REPO / 'dm/host/a32'
sys.path.insert(0, str(REPO / 'dm/tools'))
from a32 import hostsigs   # noqa: E402

# What the bridge still refuses, by the start of the name: structs by value and results that are structs, in functions of Switch 2 programs and of SDKs no 32-bit game
# is known to have, and the telemetry call that writes its result through x8
REFUSED = {
    '_Z24nvnNativeImageInitialize': 1, '_Z30nvnNativeImageBuilderSetFormat': 1, '_Z35nvnTextureInitializeFromNativeImage': 1,
    '_ZN2nn3jit': 4, '_ZN2nn4chat': 3, '_ZN2nn5audio20GetInputStreamFormat': 1, '_ZN2nn5audio24GetInputStreamStatistics': 1, '_ZN2nn5audio25GetOutputStreamStatistics': 1,
    '_ZN2nn5codec25MakeDecodeImagePreference': 2, '_ZN2nn5codec3sdk34MakeDecodeImagePreferenceForCompat': 1, '_ZN2nn5codec31InitializeDecoderAliasImagePool': 1,
    '_ZN2nn5codec29ReleaseAv1DecoderOutputBuffer': 1, '_ZN2nn5codec29ReleaseVp8DecoderOutputBuffer': 1, '_ZN2nn5codec29ReleaseVp9DecoderOutputBuffer': 1,
    '_ZN2nn5codec30ReleaseH264DecoderOutputBuffer': 1, '_ZN2nn5prepo10PlayReport4SendERKNS_7account3UidE': 1,
}

COMMON = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "a32_bridge.h"
#include "a32_hostsigs.h"
const char a32_thunks[1]; uint64_t a32_thunk_call(uint64_t i, const uint64_t *x) { (void)i; (void)x; return 0; }
void a32_hostcall(void *fn, const uint64_t *x, const uint64_t *v, const uint64_t *st, uint64_t n, uint64_t *out) {
    (void)v; (void)st; if (n) abort();
    out[0] = ((uint64_t (*)(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t))fn)(x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7]);
}
'''

NAMES = COMMON + r'''
int main(void) {
    for (size_t i = 0; i < sizeof a32_hostsigs / sizeof *a32_hostsigs; i++) {
        const a32_hostsig *s = &a32_hostsigs[i]; char b[1024]; int pos[64]; snprintf(b, sizeof b, "%s", s->name);
        for (int k = a32_narrow_positions(s->name, pos, 64); k-- > 0;) b[pos[k]] = b[pos[k]] == 'm' ? 'j' : 'i';   /* size_t and long are 32 bits wide in the game */
        a32_bridge p; const char *why = a32_bridge_plan(&p, b, s->ret, s->params, (void *)main);
        printf("%s %s\n", b, why ? why : "ok");
    }
    return 0;
}
'''

FONT = COMMON + r'''
#include <assert.h>
#include <sys/mman.h>
#include "hle_fontll.c"
__thread int dm_core_excl_held;
void (*dm_core_excl_release)(void);
static void *finalized; static void on_final(void *e) { finalized = e; }
void *(*dm_fontll_enter)(void *, const char *); void (*dm_fontll_leave)(void *); void (*dm_fontll_finalized)(void *) = on_final;
uint64_t dm_thread_id_self(void) { return 1; }
int dm_thread_core_excl_wait(uint64_t owner) { (void)owner; return 0; }
void dm_thread_describe(uint64_t id, char *buf, size_t n) { snprintf(buf, n, "%d", (int)id); }
void dm_thread_native_wait(int entering) { (void)entering; }
int dm_guest_ptr4 = 1; void *(*dm_guest_low_try)(size_t);

/* the SDK's engine: what it was called with */
static uint64_t got[8]; static int calls;
static uint64_t sdk(void *self, uint64_t a1, uint64_t a2, uint64_t a3, uint64_t a4, uint64_t a5, uint64_t a6, uint64_t a7) {
    got[0] = (uintptr_t)self; got[1] = a1; got[2] = a2; got[3] = a3; got[4] = a4; got[5] = a5; got[6] = a6; got[7] = a7; calls++; return 0xC0DE;
}
static const char *asked; void *guest_sym(const char *name) { asked = name; return (void *)sdk; }
#define E "_ZN2nn6fontll18ScalableFontEngine"
static const struct { const char *name; void *fn; int n; } CALLS[] = {FUNCTIONS};

int main(void) {
    uint8_t *m = MAP_FAILED;   /* the game's memory: below 4 GB */
    for (uintptr_t at = 0x20000000; at < 0x70000000 && m != (uint8_t *)at; at += 0x1000000) { if (m != MAP_FAILED) munmap(m, 1 << 16); m = mmap((void *)at, 1 << 16, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); if (m == (uint8_t *)at) break; }
    assert(m != MAP_FAILED && !((uint64_t)(uintptr_t)m >> 32)); uint32_t self = (uint32_t)(uintptr_t)m + 0x100;
    for (size_t i = 0; i < sizeof CALLS / sizeof *CALLS; i++) {
        const a32_hostsig *s = a32_hostsigs; while (strcmp(s->name, CALLS[i].name)) s++;
        char b[256]; int pos[64]; snprintf(b, sizeof b, "%s", s->name);
        for (int k = a32_narrow_positions(s->name, pos, 64); k-- > 0;) b[pos[k]] = b[pos[k]] == 'm' ? 'j' : 'i';
        a32_bridge p; const char *why = a32_bridge_plan(&p, b, s->ret, s->params, CALLS[i].fn);
        if (why) { printf("%s: %s\n", b, why); return 1; }
        /* self and three arguments in r0 to r3, the rest on the stack, a word each */
        a32_ctx c; memset(&c, 0, sizeof c); c.r[13] = (uint32_t)(uintptr_t)m + 0x8000; c.r[14] = 0x1234;
        uint32_t *st = (uint32_t *)(m + 0x8000); c.r[0] = self;
        for (int k = 1; k <= 8; k++) { uint32_t v = 0x1000u + (uint32_t)k; if (k < 4) c.r[k] = v; else st[k - 4] = v; }
        calls = 0; finalized = NULL; why = a32_bridge_call(&p, &c);
        if (why || calls != 1 || c.r[0] != 0xC0DE || c.next_pc != 0x1234 || strcmp(asked, s->name) || got[0] != self) { printf("%s: %s, %d calls\n", b, why ? why : "called wrong", calls); return 1; }
        for (int k = 1; k < 8; k++) if (got[k] != (k <= CALLS[i].n ? 0x1000u + (unsigned)k : 0)) { printf("%s: argument %d is %#llx\n", b, k, (unsigned long long)got[k]); return 1; }
        if (!finalized != !strstr(b, "8FinalizeEv")) { printf("%s: the end of an engine\n", b); return 1; }
        printf("%s ok\n", b);
    }
    return 0;
}
'''
# the members of hle_fontll.c: the name in the SDK, the host's function, the parameters its name has past this
MEMBERS = [
    ('8FinalizeEv', 'Finalize', 0), ('14GetFontMetricsEPNS0_7MetricsE', 'GetFontMetrics', 1), ('7SetFontEPc', 'SetFont', 1), ('8SetScaleEiiii', 'SetScale', 4),
    ('13SetBoldWeightEi', 'SetBoldWeight', 1), ('15SetOutlineWidthEt', 'SetOutlineWidth', 1), ('8SetFlagsENS1_5FlagsE', 'SetFlags', 1), ('11SetAutoHintEb', 'SetAutoHint', 1),
    ('10GetAdvanceEPsS2_PiS3_jt', 'GetAdvance', 6), ('10GetKerningEPiS2_jj', 'GetKerning', 4), ('22CheckTtfKernTableExistEv', 'CheckTtfKernTableExist', 0),
    ('15CheckGlyphExistEj', 'CheckGlyphExist', 1), ('15AcquireGlyphmapEjt', 'AcquireGlyphmap', 2), ('13ReleasesGlyphEPv', 'ReleasesGlyph', 1), ('8GetErrorEv', 'GetError', 0),
    ('25InitializeOtfKerningTableEPFPvmmS2_ES2_', 'InitKerning', 2), ('25InitializeOtfKerningTableEPFPvmmS2_ES2_b', 'InitKerningB', 3),
    ('17AcquireOtfKerningEPKNS0_15OtfKerningTableEjjj', 'AcquireOtfKerning', 4), ('22AcquireOtfKerningFirstEPKNS0_15OtfKerningTableEjj', 'AcquireOtfKerningFirst', 3),
    ('21AcquireOtfKerningLastEPKNS0_15OtfKerningTableEjj', 'AcquireOtfKerningLast', 3), ('20AcquireRawOtfKerningEPKNS0_15OtfKerningTableEjj', 'AcquireRawOtfKerning', 3),
    ('25AcquireRawOtfKerningFirstEPKNS0_15OtfKerningTableEj', 'AcquireRawOtfKerningFirst', 2), ('24AcquireRawOtfKerningLastEPKNS0_15OtfKerningTableEj', 'AcquireRawOtfKerningLast', 2)]


@unittest.skipUnless(shutil.which('cc'), 'a C compiler required')
class Names(unittest.TestCase):
    def build(self, source, files=()):
        """source with the bridge and the host's own table → what it prints"""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'a32_hostsigs.h').write_text(hostsigs.c_header(hostsigs.scan([REPO / x for x in hostsigs.HOST_DIRS])), encoding='utf-8')
            for name, text in files: (d / name).write_text(text, encoding='utf-8')
            (d / 't.c').write_text(source, encoding='utf-8')
            exe = d / 't.exe'
            b = hostcc.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-function', '-I', str(d), '-I', str(A32), '-o', str(exe), str(d / 't.c'), str(A32 / 'a32_bridge.c'),
                            *([] if hostcc.WINDOWS else ['-pthread'])], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr)
            r = subprocess.run([str(exe)], capture_output=True, encoding='utf-8', timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        return r.stdout.splitlines()

    def test_every_host_function_a_32_bit_game_may_call(self):
        lines = [l.split(' ', 1) for l in self.build(NAMES)]
        self.assertGreater(len(lines), 1400)
        refused, left = {n: why for n, why in lines if why != 'ok'}, dict(REFUSED)
        for n, why in refused.items():
            k = next((k for k in left if n.startswith(k) and left[k]), None)
            self.assertIsNotNone(k, f'{n}: {why}. A 32-bit game that calls it stops: declare it with the parameters of its name')
            left[k] -= 1
        self.assertEqual({k: v for k, v in left.items() if v}, {}, 'no longer refused: take it out of REFUSED')

    def test_a_function_that_reads_registers_itself_is_refused(self):   # PlayReport::Send writes its result through x8, which a 32-bit game does not set
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'a.c').write_text('static void h_a(void) __attribute__((naked));\nHLE_FORCE("_Z1ai", "why", void, h_a, void) { }\nHLE_FORCE("_Z1bi", "why", void, h_b, void) { }\n', encoding='utf-8')
            self.assertEqual(hostsigs.scan([d]), [('_Z1ai', 'v', '?'), ('_Z1bi', 'v', '')])

    def test_the_font_engine(self):
        src = (REPO / 'dm/host/hle_fontll.c').read_text(encoding='utf-8')
        self.assertEqual(src.count('"_ZN2nn6fontll18ScalableFontEngine'), len(MEMBERS), 'a member this test does not call')
        table = ', '.join(f'{{E "{n}", (void *)h_fontll_{c}, {k}}}' for n, c, k in MEMBERS)
        out = self.build(FONT.replace('FUNCTIONS', table), [('hle.h', HLE_H), ('hle_fontll.c', src)])
        self.assertEqual([l for l in out if not l.endswith(' ok')], []); self.assertEqual(len(out), len(MEMBERS))


if __name__ == '__main__':
    unittest.main()
