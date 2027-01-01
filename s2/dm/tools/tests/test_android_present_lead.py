"""3DECKER-NX: who is asked for a later vsync in a 60 Hz mode (DM_PRESENT_LEAD, vka_present.c). The production lines run with a stand-in for vka_tick_ask (vka_tick.c): a
game that asks for the 60 Hz mode (its profile's display_slow, or DM_DISPLAY_SLOW=1) in such a mode, and nobody else: no other game, no 120 Hz mode, not with frame generation."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

PRESENT = Path(__file__).resolve().parents[2] / 'gfx/vk_android/vka_present.c'


def compiler_works():
    """A cc whose programs build and run here: on Windows one can be found that cannot (the test's own code is not what is tried)"""
    if not shutil.which('cc'): return False
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / 'try.c', Path(tmp) / 'try'
        src.write_text('#include <stdlib.h>\nint main(void) { return setenv("A", "1", 1); }\n', encoding='utf-8')
        try: return not subprocess.run(['cc', '-std=gnu11', '-o', str(exe), str(src)], capture_output=True).returncode and not subprocess.run([str(exe)]).returncode
        except OSError: return False


@unittest.skipUnless(compiler_works(), 'a working C compiler with setenv is required')
class PresentLead(unittest.TestCase):
    def test_only_a_game_that_asks_in_a_60_hz_mode(self):
        s = PRESENT.read_text(encoding='utf-8')
        lead = s.index('static int present_lead(void)')
        ask = s.index('uint64_t asked = !g_fg_on')
        code = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
static int profile;
#define DM_GAME_DISPLAY_SLOW profile
static int env(const char *k, int def) { const char *e = getenv(k); return e && *e ? atoi(e) : def; }
#define VKA_ENV(k, def) env(k, def)
enum { PRING = 512 };
static int g_fg_on; static uint64_t g_refresh_ns, g_asked[PRING];
typedef struct { uint64_t ticket; } pq_item;
static int64_t vka_tick_ask(uint64_t period, int lead) { return lead > 0 && period ? 777000 + lead : 0; }
''' + s[lead:s.index('\n}', lead) + 2] + r'''
static uint64_t shown(int fg, double hz) {   // the time the image is asked for: 5 = as before
    static pq_item item; pq_item *it = &item; it->ticket++; g_fg_on = fg; g_refresh_ns = (uint64_t)(1e9 / hz); g_asked[it->ticket % PRING] = 9;
    uint64_t want = 5, period = 33333333;
    ''' + s[ask:s.index('\n            g_last_desired = want;', ask)] + r'''
    assert(g_asked[it->ticket % PRING] == (want == 5 ? 0 : want));   // what the line in front of the screen is judged by (timing_poll)
    return want;
}
int main(void) {
    assert(shown(0, 59.7) == 5 && shown(0, 120) == 5 && shown(1, 60) == 5);   // no game asks by itself
    profile = 1;
    assert(shown(0, 59.7) == 777001 && shown(0, 60) == 777001);
    assert(shown(0, 118.25) == 5 && shown(0, 120) == 5 && shown(0, 90) == 5);
    assert(shown(1, 60) == 5);   // frame generation has its own times
    setenv("DM_PRESENT_LEAD", "0", 1); assert(shown(0, 60) == 5); unsetenv("DM_PRESENT_LEAD");
    setenv("DM_DISPLAY_SLOW", "0", 1); assert(shown(0, 60) == 5);   // the player's setting wins over the profile
    profile = 0; setenv("DM_DISPLAY_SLOW", "1", 1); assert(shown(0, 60) == 777001);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 'lead.c', Path(tmp) / 'lead'
            src.write_text(code, encoding='utf-8')
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-o', str(exe), str(src)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    unittest.main()
