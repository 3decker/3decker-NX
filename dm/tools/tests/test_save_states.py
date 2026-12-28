"""Save states (dm/host/hle_savestate.c, SaveStates.java; peanuts-docs/reference/savestates.md) are experimental: with the switch off, which is the default, a game must get none of
their addresses, threads or allocators. Source checks: each fixed address is behind dm_ss_on(), the launcher sets the switch and loads nxplace only for a game whose player asked,
and the launcher's texts for the host's refusals are translated."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'


def read(p): return (REPO / p).read_text(encoding='utf-8')


class SaveStates(unittest.TestCase):
    def test_switch_default_off(self):
        h = read('dm/host/hle_savestate.h')
        self.assertIn('getenv("DM_SAVESTATES")', h)
        self.assertRegex(read('android/host/CMakeLists.txt'), r'NX_SAVESTATES')
        prefs = (JAVA / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('getBoolean(gameKey("save_states", titleId), false)', prefs)

    def test_fixed_addresses_gated(self):
        # Each user of a fixed address asks dm_ss_on() on its own line, or in the function that hands the memory out
        for path, line in (('dm/host/loader.c', 'plat_map_at('), ('dm/host/plat/front_android.c', 'plat_main_stack_run(guest)'), ('dm/host/thread.c', 'tls_take(own) :'),
                           ('dm/host/hle_guestthread.c', 'dm_lend(sizeof *t)'), ('dm/host/hle_audren.c', 'owned = dm_lend(need)')):
            hits = [s for s in read(path).splitlines() if line in s]
            self.assertTrue(hits, f'{path}: {line} is gone')
            for s in hits: self.assertIn('dm_ss_on()', s, f'{path}: {line} without the switch')
        nvn = read('dm/gfx/nvn/hle_nvn.c')
        self.assertRegex(nvn, r'static uint8_t \*cmdwin_take\(size_t n\) \{[^\n]*\n    if \(!dm_ss_on\(\)\) return malloc\(n\);')
        self.assertRegex(nvn, r'static void \*vpool_room\([^\n]*\n#if PLAT_ANDROID\n    if \(!dm_ss_on\(\)\) return NULL;')
        self.assertRegex(read('dm/host/hle_uemalloc.c'), r'static void ueh_use\(void\) \{[^\n]*if \(!dm_ss_on\(\)\) return; g_ueh =')

    def test_launcher(self):
        game = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('Native.load(id, SaveStates.on(this, id))', game)
        self.assertIn('if (SaveStates.on(this, id)) env.add("DM_SAVESTATES=1");', game)
        self.assertNotRegex(game, r'Native\.lifecycle\([0-5]\)', 'a suspension while a state is written would meet the stopped threads')
        self.assertIn('if (states) place(); System.loadLibrary("nxhost")', (JAVA / 'Native.java').read_text(encoding='utf-8'))
        self.assertIn("'nxhost', 'nxplace', 'nxlaunch'", read('android/app/build.gradle'), 'the APK carries nxplace')
        ss = (JAVA / 'SaveStates.java').read_text(encoding='utf-8')
        self.assertIn('!"mali".equals(BuildConfig.NX_FLAVOR)', ss)
        self.assertLess(ss.index('SaveStore.backupRunning('), ss.index('Native.stateLoad('), 'the save is copied before a load')

    def test_header_layout(self):
        # SaveStates.java reads hdr_t.bound out of the file: magic 8, ver and size 8, eight 64-bit numbers, title 32
        self.assertIn('char magic[8]; uint32_t ver, size; uint64_t host, run, clock, wall, rest, restn, raw, packed; char title[32], bound[96];', read('dm/host/hle_savestate.c'))
        self.assertIn('BOUND_AT = 112, BOUND_N = 96', (JAVA / 'SaveStates.java').read_text(encoding='utf-8'))

    def test_parts_written_and_read(self):
        # Every part that is saved is also written, put back and freed; the last place a load is refused comes before anything is put back
        c = read('dm/host/hle_savestate.c')
        for p in ('threads', 'map', 'fs', 'audren', 'rens', 'aouts'):
            for f in ('save', 'free', 'io', 'load'): self.assertRegex(c, rf'dm_ss_{p}_{f}\((?:s->|a, &s->|\))', f'{p}: no {f}')
        load = c[c.index('int dm_state_load('):]
        self.assertLess(load.index('dm_ss_fs_fit('), load.index('dm_ss_threads_load('))
        self.assertNotIn('dm_audren_served', c)

    def test_said_beforehand(self):
        ss, set_, about = ((JAVA / f).read_text(encoding='utf-8') for f in ('SaveStates.java', 'GameSettings.java', 'GameAbout.java'))
        never = ss[ss.index('static String never('):ss.index('static String last(')]
        for s in ('!available(c)', 'Pack.guestVulkan(titleId)', 'Pack.a32('): self.assertIn(s, never)
        host = read('dm/host/hle_savestate.c') + read('dm/host/hle_thread.c')
        for s in re.findall(r'return "((?:this game|32-bit)[^"]+)"', never): self.assertIn(f'"{s}"', host, "the host's words")
        self.assertIn('SaveStates.never(a, id, g.packDir)', set_); self.assertIn('st.toggle.setEnabled(false)', set_)
        self.assertIn('SaveStates.pageLine(a, id, g.packDir)', about)
        said = re.findall(r'return "([^"]+)"', never) + re.findall(r'Lang\.(?:any|format)\(c, "([^"]+)"', ss) + ['Not available for this game', 'Switch 2 games have no save states yet: save inside the game.', 'the game is changing the files it keeps in memory']
        for lang in ('es', 'pt'):
            have = {l.split('\t')[0] for l in read(f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').splitlines()}
            for s in said: self.assertIn(s, have, f'{lang}: not translated')

    def test_refusals_translated(self):
        c = read('dm/host/hle_savestate.c')
        body = c[c.index('static int allowed('):c.index('int dm_state_save(')]
        said = re.findall(r'(?:w = |\? )"([^"%]+)"', body)
        self.assertGreaterEqual(len(said), 7)
        for lang in ('es', 'pt'):
            have = {l.split('\t')[0] for l in read(f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').splitlines()}
            for s in said: self.assertTrue(s in have, f"{lang}: not translated: {s}")
            for s in re.findall(r'\bt\("([^"]+)"\)', (JAVA / 'SaveStates.java').read_text(encoding='utf-8')): self.assertTrue(s in have, f"{lang}: not translated: {s}")


if __name__ == '__main__': unittest.main()
