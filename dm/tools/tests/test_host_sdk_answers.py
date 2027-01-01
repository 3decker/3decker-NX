"""SDK calls that games brought from other profiles make and the host did not answer: the boot screen's message and the reminder alarms' service (Fit Boxing 3), the rest of the six-axis
calls (Nintendo Switch Sports), the inline keyboard that answers its opening (GRID Autosport, DM_SWKBD_INLINE_ECHO), the friends notification queue (Civilization VII, DM_FRIENDS_QUEUE), the steady clock's now() (Mega Man Legacy Collection) and the adjustable clocks (Layton's Mystery Journey). The host's own C, on this computer,
over a small stand-in for hle.h (the host itself is for arm64 Android)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_time_zone_rule as tz  # noqa: E402  its stand-in for hle.h, with Windows' clocks

HOST = Path(__file__).resolve().parents[2] / 'host'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)

CLOCKS = r'''
#undef NDEBUG
#include <assert.h>
#include "hle_time.c"
int main(int argc, char **argv) {
    int net = argc > 1; int64_t t = -7, u; uint8_t tp[24], c[0x20], a[0x20];
    memset(c, 0xa5, 0x20); memset(a, 0xa5, 0x20);
    assert(h_time_SteadyNow(tp) == RES_OK && h_time_SteadyClockNow() == *(int64_t *)tp && h_time_SteadyClockNow() > 0);
    u = h_time_now(); assert(u == 1700000000);
    h_time_AdjUserAdjust(); h_time_AdjNetAdjust();
    assert(h_time_adj_now() == u && h_time_AdjGetCurrentTime(&t) == RES_OK && t == u);
    assert(h_time_GetContext(c) == RES_OK && h_time_AdjContext(a) == RES_OK && !memcmp(a, c, 0x20));
    memset(a, 0xa5, 0x20); t = -7;
    if (net) {
        assert(h_time_NetNow(&t) == RES_OK && t == u && h_time_AdjNetNow(&t) == RES_OK && h_time_net_now() == u && h_time_adj_net_now() == u);
        assert(h_time_NetContext(a) == RES_OK && !memcmp(a, c, 0x20) && h_time_AdjNetContext(a) == RES_OK);
    } else {   /* every game without the option: unavailable, with nothing written */
        assert(h_time_NetNow(&t) == RES_FAIL && h_time_AdjNetNow(&t) == RES_FAIL && t == -7 && !h_time_net_now() && !h_time_adj_net_now());
        assert(h_time_NetContext(a) == 0x74 && h_time_AdjNetContext(a) == 0x74 && a[0] == 0xa5 && a[0x1f] == 0xa5);
    }
    return 0;
}
'''

SMALL = r'''
#undef NDEBUG
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t Result;
#define RES_OK 0u
#define LOG(...) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
typedef struct { float gyro[3]; } motion_state;
static int live;
static int player_of(uint32_t id) { return (int)id; }
static int motion_live(int p, motion_state *ms) { (void)p; (void)ms; return live; }
'''
SIX = r'''
int main(void) {
    uint32_t p1 = 0, right = 1u << 16, full = 2u << 16, handheld = 0x20u << 8, bad_id = 9u << 8, bad_dev = 3u << 16;
    uint8_t info[0xd0], cal[0x748], want[0x744]; float f;
    memset(info, 0xa5, sizeof info); assert(h_hid_SixIcInfo(info, &p1) == RES_OK);
    memcpy(&f, info, 4); assert(f == 2000); memcpy(&f, info + 0x64, 4); assert(f == 8); assert(info[0xc8] == 0xa5);
    assert(h_hid_SixIcInfo(info, &bad_id) == 0x58aca && h_hid_SixIcInfo(info, &bad_dev) == 0xd6ca && h_hid_SixIcInfo(info, &handheld) == RES_OK);
    assert(!h_hid_SixNewly(&p1)); h_hid_SixNewlyReset(&p1);
    memset(cal, 0xa5, sizeof cal); assert(h_hid_SixCalLoad(cal, &p1) == RES_OK && !cal[0] && !cal[0x743] && cal[0x744] == 0xa5);
    live = 1; assert(h_hid_SixCalLoad(cal, &p1) == (202u | 108u << 9));
    for (int i = 0; i < 0x744; i++) want[i] = (uint8_t)(i * 7 + 1);
    assert(h_hid_SixCalStore(&full, want) == RES_OK && h_hid_SixCalLoad(cal, &p1) == RES_OK && !memcmp(cal, want, 0x744));   /* one sensor, two names */
    assert(h_hid_SixCalLoad(cal, &right) == (202u | 108u << 9) && h_hid_SixCalStore(&bad_id, want) == 0x58aca);
    return 0;
}
'''
LOGO = r'''
static uint32_t got[4]; static int n;
static void mq_push(uint32_t m) { got[n++] = m; }
%s
int main(void) { h_oe_FinishLogo(); assert(!n); h_oe_EnableStartupLogoMessage(); assert(n == 1 && got[0] == 95); return 0; }
'''

KEYBOARD_HLE = r'''
#pragma once
#undef NDEBUG
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint32_t Result;
#define RES_OK 0u
#define LOG(...) ((void)0)
#define DM_APPLET(x) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__); static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
static void *guest_sym(const char *n) { (void)n; return NULL; }
static int dm_sdk_major(void) { return 15; }
#ifdef _WIN32
static int setenv(const char *k, const char *v, int over) { (void)k; (void)v; (void)over; return 0; }
#endif
static void guest_clock_freeze_for(int reason, int on) { (void)reason; (void)on; }
'''
# For t_swkbd.c, which has its own guest_sym, dm_sdk_major and guest clock, and sets DM_KBD as it goes
SWKBD_HLE = r'''
#pragma once
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint32_t Result;
#define RES_OK 0u
#define LOG(...) ((void)0)
#define DM_APPLET(x) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__); static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
void *guest_sym(const char *n);
int dm_sdk_major(void);
void guest_clock_freeze_for(int reason, int on);
void dm_applet_enter(const char *name);
void dm_applet_leave(void);
#ifdef _WIN32
static inline int setenv(const char *k, const char *v, int over) { (void)over; return _putenv_s(k, v); }
static inline int unsetenv(const char *k) { return _putenv_s(k, ""); }
#endif
'''
KEYBOARD = r'''
#include "hle_swkbd.c"
static char box_start[64], seen[8][64]; static int boxes, n_seen, n_enter, utf8_seen;
int front_text_input(const char *t, const char *s, const char *g, const char *initial, int max, char *out, int cap) {
    (void)t; (void)s; (void)g; (void)max; boxes++; snprintf(box_start, sizeof box_start, "%s", initial); snprintf(out, (size_t)cap, "Ana"); return 1;
}
static void changed(const ikb_str_arg *a) { assert(a->length == a->cursor); swkbd_u16_to_u8(a->str, (size_t)a->length, seen[n_seen++], 64); }
static void enter(const ikb_str_arg *a) { assert(a->length == 3); n_enter++; }
static void changed8(const ikb_str_arg_u8 *a) { snprintf(seen[n_seen++], 64, "%s", a->str); utf8_seen++; }
static void enter8(const ikb_str_arg_u8 *a) { assert(a->length == 3); n_enter++; }
int main(int argc, char **argv) {
    int echo = argc > 1, kb, kb8; uint8_t arg[0x40] = {0}; const uint16_t old[] = {'B', 0xe9, 0};
    h_ikb_Init(&kb, NULL); h_ikb_SetChanged(&kb, changed); h_ikb_SetEnter(&kb, enter); assert(h_ikb_Calc(&kb) == 1);
    h_ikb_Appear(&kb, arg);
    if (echo) { assert(h_ikb_Calc(&kb) == 3 && n_seen == 1 && !seen[0][0] && !boxes && !n_enter); n_seen = 0; }   /* shown once, answered with an empty text */
    assert(h_ikb_Calc(&kb) == 1 && boxes == 1 && !box_start[0] && n_seen == 1 && !strcmp(seen[0], "Ana") && n_enter == 1);   /* without the option: all of it on the first Calc */
    n_seen = 0; h_ikb_SetText(&kb, old); h_ikb_Appear(&kb, arg);   /* a name that is there already */
    if (echo) { assert(h_ikb_Calc(&kb) == 3 && n_seen == 1 && !strcmp(seen[0], "B\xc3\xa9")); n_seen = 0; }
    assert(h_ikb_Calc(&kb) == 1 && boxes == 2 && !strcmp(box_start, echo ? "B\xc3\xa9" : "") && n_seen == 1);
    n_seen = 0; h_ikb_Appear(&kb, arg); if (echo) { assert(h_ikb_Calc(&kb) == 3 && !seen[0][0]); n_seen = 0; }   /* the text went with its box */
    h_ikb_Disappear(&kb); assert(h_ikb_Calc(&kb) == 1 && !n_seen && boxes == 2);
    h_ikb_SetText(&kb, old); h_ikb_Fin(&kb);
    n_enter = 0; h_ikb_Init(&kb8, NULL); h_ikb_SetChangedU8(&kb8, changed8); h_ikb_SetEnterU8(&kb8, enter8); h_ikb_Calc(&kb8); h_ikb_Appear(&kb8, arg);   /* a game with the UTF-8 callbacks, in the same slot */
    if (echo) assert(h_ikb_Calc(&kb8) == 3 && utf8_seen == 1 && !seen[0][0]);
    assert(h_ikb_Calc(&kb8) == 1 && utf8_seen == 1 + echo && n_enter == 1);
    return 0;
}
'''
PRESENCE = r'''
#include <stdlib.h>
#define RES_FAIL 0x2A2u
%s
int main(int argc, char **argv) {
    char self[0xe0], uid[16]; (void)argv; Result want = argc > 1 ? RES_OK : RES_FAIL;
    assert(h_fr_UpInit(self, uid) == want && h_fr_UpDesc(self, "x") == want && h_fr_UpCommit(self) == want);
    return 0;
}
'''
FRIENDS = r'''
#include <stdlib.h>
#define RES_FAIL 0x2A2u
%s
int main(int argc, char **argv) { assert(h_fr_NqInit(NULL, NULL) == (argc > 1 ? RES_OK : RES_FAIL)); return 0; }
'''
AUDIO_BUF = r'''
#include <stdlib.h>
typedef struct { void *ptr; uint64_t cap, size; } gbuf;
%s
int main(int argc, char **argv) {   /* Metro 2033 Redux's block: 2,048 frames of room, the one before 2,047 long */
    uint8_t room[40]; int x; memset(room, 0xa5, sizeof room); gbuf *b = (gbuf *)room; h_au_SetBuf(b, &x, 8192, 8188);
    uint64_t sdk; memcpy(&sdk, room + 0x10, 8);   /* the SDK's own function loads this */
    assert(h_au_BufPtr(b) == &x && h_au_BufSize(b) == 8188 && h_au_BufCap(b) == (argc > 1 ? 8192 : sdk) && sdk == 8188 && room[24] == 0xa5);
    return 0;
}
'''


@unittest.skipUnless(CC, 'no C compiler')
class SdkAnswers(unittest.TestCase):
    def build(self, d, src):
        (d / 't.c').write_text(src, encoding='utf-8')
        r = subprocess.run([CC, '-std=gnu11', '-D_GNU_SOURCE', '-O1', '-w', '-pthread', '-o', str(d / 't.exe'), str(d / 't.c')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        return str(d / 't.exe')

    def run_ok(self, *a, **env):
        base = {k: v for k, v in os.environ.items() if not k.startswith('DM_')}
        r = subprocess.run(a, env={**base, **env}, capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_clocks(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for f in ('hle_time.c', 'hle_note.h'): shutil.copy(HOST / f, d)
            (d / 'hle.h').write_text(tz.HLE_H, encoding='utf-8')
            exe = self.build(d, CLOCKS)
            self.run_ok(exe, DM_FIXED_TIME='1700000000', TZ='UTC')
            self.run_ok(exe, 'net', DM_FIXED_TIME='1700000000', TZ='UTC', DM_NET_CLOCK='1')

    def test_six_axis(self):
        s = (HOST / 'hle_hid.c').read_text(encoding='utf-8')
        part = s[s.index('#define RES_SIX_BAD_NPAD'):s.index('HLE_FORCE("_ZN2nn3hid25GetGyroscopeZeroDriftModeE')]
        with tempfile.TemporaryDirectory() as t: self.run_ok(self.build(Path(t), SMALL + part + SIX))

    def test_inline_keyboard(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for f in ('hle_swkbd.c', 'front.h', 'hle_note.h'): shutil.copy(HOST / f, d)
            (d / 'hle.h').write_text(KEYBOARD_HLE, encoding='utf-8')
            exe = self.build(d, KEYBOARD)
            self.run_ok(exe)
            self.run_ok(exe, 'echo', DM_SWKBD_INLINE_ECHO='1')

    def test_keyboard_text_check(self):   # 3DECKER-NX: the host's own unit test, on the PC (the size a game's text check gets: report #3496)
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / 'tests').mkdir()
            for f in ('hle_swkbd.c', 'front.h', 'hle_note.h'): shutil.copy(HOST / f, d)
            shutil.copy(HOST / 'tests' / 't_swkbd.c', d / 'tests')
            (d / 'hle.h').write_text(SWKBD_HLE, encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu11', '-D_GNU_SOURCE', '-DDM_TEST_HOOKS', '-O1', '-w', '-pthread', '-o', str(d / 't.exe'), str(d / 'tests' / 't_swkbd.c'), str(d / 'hle_swkbd.c')],
                               capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            self.run_ok(str(d / 't.exe'))

    def test_friends_queue(self):
        s = (HOST / 'hle_friends.c').read_text(encoding='utf-8')
        part = s[s.index('HLE_FORCE("_ZN2nn7friends17NotificationQueue10InitializeERKNS_7account3UidE"'):]
        with tempfile.TemporaryDirectory() as t:
            exe = self.build(Path(t), SMALL + FRIENDS % part[:part.index('\n}\n') + 3])
            self.run_ok(exe)
            self.run_ok(exe, 'on', DM_FRIENDS_QUEUE='1')

    def test_audio_buffer_size(self):
        s = (HOST / 'hle_audio.c').read_text(encoding='utf-8')
        part = s[s.index('HLE_FORCE("_ZN2nn5audio21SetAudioOutBufferInfoEPNS0_14AudioOutBufferEPvmm"'):s.index('HLE_FORCE("_ZN2nn5audio20AppendAudioOutBufferEPNS0_8AudioOutE')]
        with tempfile.TemporaryDirectory() as t:
            exe = self.build(Path(t), SMALL + AUDIO_BUF % part)
            self.run_ok(exe)
            self.run_ok(exe, 'on', DM_AUDIO_BUF_CAP='1')

    def test_friends_presence(self):
        s = (HOST / 'hle_friends.c').read_text(encoding='utf-8')
        part = s[s.index('static Result fr_presence(void)'):]; part = part[:part.index('// The rest of the application')]
        self.assertEqual(part.count('return fr_presence();'), 3)
        with tempfile.TemporaryDirectory() as t:
            exe = self.build(Path(t), SMALL + PRESENCE % part)
            self.run_ok(exe)
            self.run_ok(exe, 'on', DM_FRIENDS_PRESENCE='1')

    def test_only_the_games_that_ask(self):
        want = {'DM_AUDIO_BUF_CAP': {'0100D4900E82C000'}, 'DM_SWKBD_INLINE_ECHO': {'0100DC800A602000'}, 'DM_FRIENDS_QUEUE': {'0100C3601518C000'}, 'DM_FRIENDS_PRESENCE': {'010078D000F88000', '0100CD701434C000'}, 'DM_EOS_STANDIN': {'0100FE701475A000'}, 'DM_POP_OPEN_USERS': {'0100D0B00FB74001', '0100D0B00FB74002'}, 'DM_NO_PRESELECTED_USER': {'0100BDB01A0E6000'}, 'DM_OPEN_USERS_LIVE': {'010064800F66A000'}}
        tsv = {p.parent.name: p.read_text(encoding='utf-8') for p in (HOST.parent / 'games').glob('*/game.tsv')}
        for env, games in want.items(): self.assertEqual({g for g, x in tsv.items() if f'option.{env}=on' in x}, games, env)

    def test_startup_logo_message(self):
        s = (HOST / 'hle_oe.c').read_text(encoding='utf-8')
        rows = [line for line in s.splitlines() if line.startswith(('enum { MSG_EXIT', 'HLE_FORCE("_ZN2nn2oe17FinishStartupLogoEv"', 'HLE_FORCE("_ZN2nn2oe35EnableStartupLogo'))]
        self.assertEqual(len(rows), 3)
        with tempfile.TemporaryDirectory() as t: self.run_ok(self.build(Path(t), SMALL + LOGO % '\n'.join(rows)))

    def test_services(self):   # dm/host/tests/t_sf.c as it is: the alarms' service among the others
        h = (HOST / 'hle.h').read_text(encoding='utf-8')
        types = h[h.index('// PEANUTS begin: a host service that reads its request'):]
        types = types[:types.index('hle_new_event(')]; types = types[:types.rindex('\n') + 1]
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 'tests').mkdir()
            for f in ('hle_sf.c', 'hle_irs.c', 'hid_service.h', 'handle_table.h'): shutil.copy(HOST / f, d)
            shutil.copy(HOST / 'tests/t_sf.c', d / 'tests')
            (d / 'hle_savestate.h').write_text('#define DM_SS_KEEP(v)\n', encoding='utf-8')
            (d / 'hle.h').write_text('#pragma once\n' + tz.HLE_H.replace('static uint64_t guest_ns', 'static __attribute__((unused)) uint64_t guest_ns').replace('static void die(const char *w)', 'static void die(const char *w, ...)')
                                     + 'typedef struct { const void *bytes; size_t size; } hle_shmem; uint32_t hle_new_shmem(const hle_shmem *m);\n' + types + 'uint32_t hle_new_event(uint32_t *write_end); extern int dm_guest_ptr4; int dm_sdk_major(void); int dm_guest_low36(uint64_t a, uint64_t size, uint64_t *out);\n', encoding='utf-8')
            (d / 't.c').write_text('#include <stdlib.h>\n#ifdef _WIN32\n#define setenv(n, v, o) _putenv_s(n, v)\n#define unsetenv(n) _putenv_s(n, "")\n#endif\n#include "tests/t_sf.c"\n', encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu11', '-D_GNU_SOURCE', '-O1', '-w', '-pthread', '-o', str(d / 't.exe'), str(d / 't.c')], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            self.run_ok(str(d / 't.exe'))
            r = subprocess.run([str(d / 't.exe'), 'generations'], capture_output=True, text=True, encoding='utf-8'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)   # DM_HANDLE_GENERATIONS

    def test_account_async_context_is_built_by_the_sdk(self):   # 3DECKER-NX: Sky Force Reloaded frees one with delete, through the vtable only the SDK's constructor writes
        for host in (HOST, HOST.parents[1] / 's2/dm/host'):
            over = set(re.findall(r'^HLE_FORCE\("_ZN2nn7account12AsyncContext(\w+)"', (host / 'hle_account.c').read_text(encoding='utf-8'), re.M))
            self.assertNotIn('C1Ev', over, host); self.assertNotIn('C2Ev', over, host)
            self.assertIn('D1Ev', over, host)   # the SDK's deleting destructor ends in this one

    def test_each_call_is_taken_over_once(self):
        src = ''.join(p.read_text(encoding='utf-8') for p in sorted(HOST.glob('*.c')))
        names = re.findall(r'^HLE_FORCE(?:_BIG)?\("(_ZN2nn(?:4time|3hid|2oe)[^"]+)"', src, re.M)
        self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [])


if __name__ == '__main__': unittest.main()
