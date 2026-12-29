"""Time zone rules a game loads by name (GitHub issue #2621). nn::time::LoadTimeZoneRule ignored the name, so Pokémon: Let's Go and Pokémon Violet, which name GMT, got the
phone's zone from every conversion with that rule. host/hle_time.c of both hosts is compiled as it is, over a small stand-in for hle.h, and run as a phone in India, Brazil and London
(TZ as a POSIX string, so no time zone database is needed). A rule loaded by a name of UTC converts in UTC, also when the game copies it; the name the host gave the game as
the device's own, another zone's name and a rule never loaded convert in the phone's zone; a name is logged once, not at every load. From Peanuts Native #3886 (thehobbit85, GPL-3.0-or-later)"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]

HLE_H = r'''
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef uint32_t Result;
#define RES_OK 0u
#define RES_FAIL 0x2A2u
#define LOG(fmt, ...) ((void)fprintf(stderr, "[dm] " fmt "\n", ##__VA_ARGS__))
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__); static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
#if defined __linux__ || defined _WIN32   /* Bionic has strlcpy, glibc only since 2.38 */
static size_t own_strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy own_strlcpy
#endif
#ifdef _WIN32   /* mingw's struct tm has no offset or zone, and its TZ no summer time rules: the three zones of the test by hand */
#undef tzname
#undef localtime_r
#undef gmtime_r
struct own_tm { int tm_sec, tm_min, tm_hour, tm_mday, tm_mon, tm_year, tm_wday, tm_yday, tm_isdst; long tm_gmtoff; const char *tm_zone; };
static char *own_tzname[2] = {"", ""};
static void own_tzset(void) { const char *z = getenv("TZ"); own_tzname[0] = !z ? "UTC" : *z == 'I' ? "IST" : *z == '<' ? "-03" : "GMT"; }
static int64_t own_timegm(const struct own_tm *t) {
    int64_t y = t->tm_year + 1900 - (t->tm_mon < 2), era = y / 400, yoe = y - era * 400, doy = (153 * ((t->tm_mon + 10) % 12) + 2) / 5 + t->tm_mday - 1;
    return ((era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy) - 719468) * 86400 + t->tm_hour * 3600 + t->tm_min * 60 + t->tm_sec;
}
static struct own_tm *own_gm(const time_t *t, struct own_tm *o) {
    __time64_t v = *t; struct tm m; _gmtime64_s(&m, &v);
    *o = (struct own_tm){m.tm_sec, m.tm_min, m.tm_hour, m.tm_mday, m.tm_mon, m.tm_year, m.tm_wday, m.tm_yday, 0, 0, "UTC"}; return o;
}
static int own_summer(time_t t) { struct own_tm m; own_gm(&t, &m); return m.tm_mon > 2 && m.tm_mon < 9; }   /* good for July and January */
static long own_off(time_t t) { own_tzset(); char z = *own_tzname[0]; return z == 'I' ? 19800 : z == '-' ? -10800 : z == 'G' && own_summer(t) ? 3600 : 0; }
static struct own_tm *own_local(const time_t *t, struct own_tm *o) {
    long off = own_off(*t); time_t l = *t + off; own_gm(&l, o); o->tm_gmtoff = off; o->tm_isdst = off == 3600; o->tm_zone = off == 3600 ? "BST" : own_tzname[0]; return o;
}
static time_t own_mktime(struct own_tm *t) { time_t l = own_timegm(t); return l - own_off(l); }
#define tm own_tm
#define tzname own_tzname
#define tzset own_tzset
#define timegm own_timegm
#define gmtime_r own_gm
#define localtime_r own_local
#define mktime own_mktime
static struct own_tm own_last;
static struct own_tm *own_localtime(const time_t *t) { return own_local(t, &own_last); }
static struct own_tm *own_gmtime(const time_t *t) { return own_gm(t, &own_last); }
#define localtime own_localtime
#define gmtime own_gmtime
#define arc4random_buf(p, n) memset(p, 7, n)
#define strlcpy own_strlcpy
#endif
static uint64_t plat_clock_ns(clockid_t c) { struct timespec t; clock_gettime(c, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
#define LOGQ(topic, fmt, ...) LOG(fmt, ##__VA_ARGS__)   /* the Switch 2 host's */
#define NET_TRACE(...) ((void)0)
static int dm_online(void) { return 0; }
static void *guest_sym(const char *n) { (void)n; return NULL; }
static void die(const char *w) { fprintf(stderr, "%s\n", w); exit(3); }
static uint64_t guest_ns(void) { return plat_clock_ns(CLOCK_MONOTONIC); }
'''

ARM32_H = '''enum { g_is_arm32 = 0 };   /* 64-bit games only here */
#define GUEST_P(p) ((uint64_t)(uintptr_t)(p))
#define arm32_addr(p) ((uint32_t)(uintptr_t)(p))
#define arm32_out(v) ((uint32_t)(v))
#define arm32_call6(...) 0
'''
# One run of a game: its arguments are the calls it makes, in order
HARNESS = r'''
#include "hle_time.c"
static uint8_t rule[0x4000], other[0x4000];   /* TimeZoneRule on Horizon */
static char dev[0x24];
static void load(const char *s) { char name[0x24] = {0}; strncpy(name, s, sizeof name - 1); if (h_time_LoadRule(rule, name)) puts("load failed"); }
/* the calendar of t with the rule, its additional information, and how far off the way back comes out */
static void show(int64_t t) {
    CalendarTime ct; CalendarAdditionalInfo ai; int64_t back = 0; int n = -1;
    h_time_ToCalendarTimeRule(&ct, &ai, &t, rule); h_time_ToPosixTimeRule(&n, &back, 1, &ct, rule);
    printf("%04d-%02d-%02d %02d:%02d %s %d dst=%u n=%d %+lld\n", ct.year, ct.month, ct.day, ct.hour, ct.minute, ai.tzname, ai.offset, ai.dst, n, (long long)(back - t));
}
int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!strncmp(a, "load=", 5)) load(a + 5);
        else if (!strcmp(a, "load-device")) load(dev);
        else if (!strcmp(a, "device")) { h_time_LocName(dev); printf("device %s\n", dev); }
        else if (!strcmp(a, "snapshot")) { uint8_t s[0xd0]; h_time_Snapshot(s); printf("snapshot %s\n", (char *)s + 0xa8); }
        else if (!strcmp(a, "swap")) { memcpy(other, rule, sizeof rule); memset(rule, 0, sizeof rule); }
        else if (!strcmp(a, "swap-back")) memcpy(rule, other, sizeof rule);
        else if (!strcmp(a, "summer")) show(1782907200);   /* 2026-07-01 12:00 UTC */
        else if (!strcmp(a, "winter")) show(1768478400);   /* 2026-01-15 12:00 UTC */
        else if (!strcmp(a, "local-by-rule")) {   /* the phone's calendar, read back with the rule */
            CalendarTime ct; int64_t t = 1782907200, out = 0; int n; h_time_ToCalendarTime(&ct, NULL, &t); h_time_ToPosixTimeRule(&n, &out, 1, &ct, rule);
            printf("%+lld\n", (long long)(out - t));
        } else return 2;
    }
    return 0;
}
'''

INDIA, BRAZIL, LONDON = 'IST-5:30', '<-03>3', 'GMT0BST,M3.5.0/1,M10.5.0'
GMT = '2026-07-01 12:00 GMT 0 dst=0 n=1 +0'
GMT_NAMES = ('GMT', 'GMT0', 'GMT+0', 'GMT-0', 'Greenwich', 'Etc/GMT', 'Etc/GMT0', 'Etc/GMT+0', 'Etc/GMT-0', 'Etc/Greenwich')
UTC_NAMES = ('UTC', 'UCT', 'Universal', 'Zulu', 'Etc/UTC', 'Etc/UCT', 'Etc/Universal', 'Etc/Zulu')


@unittest.skipUnless(shutil.which('cc'), 'a C compiler required')
class TimeZoneRule(unittest.TestCase):
    HOST = ROOT / 'dm/host'

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        d = Path(tmp.name)
        shutil.copy(cls.HOST / 'hle_time.c', d)
        shutil.copy(ROOT / 'dm/host/hle_note.h', d)
        if (cls.HOST / 'tz_rule.h').is_file(): shutil.copy(cls.HOST / 'tz_rule.h', d)
        (d / 'hle.h').write_text(HLE_H, encoding='utf-8')
        (d / 'arm32_hooks.h').write_text(ARM32_H, encoding='utf-8')
        (d / 'h.c').write_text(HARNESS, encoding='utf-8')
        cls.exe = d / 'h'
        r = subprocess.run(['cc', '-std=gnu11', '-D_GNU_SOURCE', '-O1', '-w', '-pthread', '-o', str(cls.exe), str(d / 'h.c')], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr)

    def game(self, tz, *calls):
        """What a game that makes these calls sees on a phone in time zone tz, and the host's log lines about rules"""
        env = {k: v for k, v in os.environ.items() if not k.startswith('DM_')}
        r = subprocess.run([str(self.exe), *calls], env={**env, 'TZ': tz}, capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines(), [line for line in r.stderr.splitlines() if 'LoadTimeZoneRule' in line]

    def known(self, name): return True

    def test_names_of_utc(self):
        for tz in (INDIA, BRAZIL, LONDON):
            for names, zone in ((GMT_NAMES, 'GMT'), (UTC_NAMES, 'UTC')):
                for name in filter(self.known, names):
                    with self.subTest(tz=tz, name=name):
                        self.assertEqual(self.game(tz, f'load={name}', 'summer')[0], [GMT.replace('GMT', zone)])

    def test_local_calendar_read_as_gmt(self):
        # The phone's calendar converted back with the GMT rule gives its local time in seconds, not UTC's. Pokémon Scarlet calls these two equally often
        self.assertEqual(self.game(INDIA, 'load=GMT', 'local-by-rule')[0], ['+19800'])
        self.assertEqual(self.game(BRAZIL, 'load=GMT', 'local-by-rule')[0], ['-10800'])

    def test_the_rule_buffer_carries_the_zone(self):
        ist = '2026-07-01 17:30 IST 19800 dst=0 n=1 +0'
        # never loaded; loaded; loaded again with the device's name; a copy of the first rule; that buffer loaded with GMT again
        out, _ = self.game(INDIA, 'summer', 'load=GMT', 'summer', 'swap', 'device', 'load-device', 'summer', 'swap-back', 'summer', 'load=IST', 'summer', 'load=GMT', 'summer')
        self.assertEqual(out, [ist, GMT, 'device IST', ist, GMT, ist, GMT])

    def test_another_zone_is_the_phones(self):
        out, log = self.game(BRAZIL, 'load=Asia/Tokyo', 'summer', 'load=Etc/GMT+3', 'summer')
        self.assertEqual(out, ['2026-07-01 09:00 -03 -10800 dst=0 n=1 +0'] * 2)
        self.assertEqual(log, [f'[dm] [RED] time::LoadTimeZoneRule {n}: the host has no rule for this zone, the device\'s (-03) is used instead' for n in ('Asia/Tokyo', 'Etc/GMT+3')])

    def test_london(self):
        bst, winter = '2026-07-01 13:00 BST 3600 dst=1 n=1 +0', '2026-01-15 12:00 GMT 0 dst=0 n=1 +0'
        # a game that names GMT itself; a clock snapshot holds the device's name too, and does not change that
        self.assertEqual(self.game(LONDON, 'load=GMT', 'summer', 'snapshot', 'load=GMT', 'summer')[0], [GMT, 'snapshot GMT', GMT])
        # a game that loads the name it was given for the device: the phone's zone with its summer time
        self.assertEqual(self.game(LONDON, 'device', 'load-device', 'summer', 'winter', 'load=Etc/GMT', 'summer')[0], ['device GMT', bst, winter, GMT])

    def test_one_line_per_name(self):
        _, log = self.game(INDIA, *['load=GMT', 'load=IST'] * 500)
        self.assertEqual(log, ['[dm] time::LoadTimeZoneRule GMT: UTC', "[dm] time::LoadTimeZoneRule IST: the device's time zone"])

    def test_each_call_is_taken_over_once(self):
        src = ''.join(p.read_text(encoding='utf-8') for p in sorted(self.HOST.glob('*.c')))
        for name in ('21GetDeviceLocationNameEPNS0_12LocationNameE', '16LoadTimeZoneRuleEPNS0_12TimeZoneRuleERKNS0_12LocationNameE'):
            self.assertEqual(len(re.findall(rf'HLE_FORCE\("_ZN2nn4time{name}"', src)), 1, name)


@unittest.skipUnless(Path('/usr/share/zoneinfo/Asia/Tokyo').is_file(), 'needs the time zone files')
class TimeZoneRuleS2(TimeZoneRule):
    """The Switch 2 host (Asterwake 2.0) reads the named zone's own rule from the zone files, so another zone converts in that zone; a name they do not have is not found,
    unless it is the device's own"""
    HOST = ROOT / 's2/dm/host'

    def known(self, name): return Path('/usr/share/zoneinfo', name).is_file()   # Ubuntu keeps the old names in a package of their own; a phone has them

    def test_the_rule_buffer_carries_the_zone(self):
        ist = '2026-07-01 17:30 IST 19800 dst=0 n=1 +0'
        out, _ = self.game(INDIA, 'summer', 'load=GMT', 'summer', 'swap', 'device', 'load-device', 'summer', 'swap-back', 'summer')
        self.assertEqual(out, [ist, GMT, 'device IST-5:30', ist, GMT])   # (the name is TZ's own text; a phone's is a zone's name)

    def test_another_zone_is_the_phones(self):
        out, log = self.game(BRAZIL, 'load=Asia/Tokyo', 'summer', 'load=Etc/GMT+3', 'summer')
        self.assertEqual(out, ['2026-07-01 21:00 JST 32400 dst=0 n=1 +0', '2026-07-01 09:00 -03 -10800 dst=0 n=1 +0'])
        self.assertEqual(log, ['[dm] time::LoadTimeZoneRule Asia/Tokyo', '[dm] time::LoadTimeZoneRule Etc/GMT+3'])

    def test_a_name_nobody_has(self):
        out, log = self.game(INDIA, 'load=No/Where', 'device', 'load-device')
        self.assertEqual(out, ['load failed', 'device IST-5:30'])
        self.assertEqual(log, ['[dm] [RED] time::LoadTimeZoneRule: no zone named "No/Where"', "[dm] time::LoadTimeZoneRule IST-5:30: not in the zone files, the device's zone is used"])

    def test_london(self):
        bst, winter = '2026-07-01 13:00 BST 3600 dst=1 n=1 +0', '2026-01-15 12:00 GMT 0 dst=0 n=1 +0'
        self.assertEqual(self.game(LONDON, 'load=GMT', 'summer', 'snapshot', 'load=GMT', 'summer')[0], [GMT, f'snapshot {LONDON}', GMT])
        self.assertEqual(self.game(INDIA, 'load=Europe/London', 'summer', 'winter')[0], [bst, winter])   # whatever the phone's zone

    def test_one_line_per_name(self):   # a line for each load
        _, log = self.game(INDIA, 'load=GMT')
        self.assertEqual(log, ['[dm] time::LoadTimeZoneRule GMT'])


if __name__ == '__main__':
    unittest.main()
