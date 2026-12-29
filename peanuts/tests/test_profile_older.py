"""A build with code mods keeps the profile.bin of the app version that made it. The host (dm/peanuts/profile/profile_rt.c) reads the released layouts that are today's without some of
its last fields (OLDER in gen_runtime_profile.py), with 0 for those, and refuses everything else as before; the app (GenericProfile.OLDER) goes by the same list."""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RT = REPO / 'dm/peanuts/profile'
sys.path.insert(0, str(RT))
import gen_runtime_profile as gen  # noqa: E402
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
JAVA = REPO / 'android/app/src/main/java/dev/peanuts'
GAME = '01007F600B134000'   # it sets nvn_own_minor, a key 2.0.3 did not have

HARNESS = r'''#include "profile_rt.h"
#include <stdio.h>
int main(int c, char **v) {
    for (int i = 1; i < c; i++) {
        const char *e = profile_rt_load(v[i]);
        if (e) { printf("refused\n"); continue; }
        printf("%s %u", g_profile.id, g_profile.cmd_reclaim_write);
        printf(" %u %u %u %u", g_profile.net_ipv4_literal, g_profile.net_local_sockets, g_profile.unorm_tie_rtne, g_profile.ldn_device_disabled);
        printf(" %u %u %u %u %u %u %d\n", g_profile.movie_video_outputs, g_profile.audio_follow_off, g_profile.nvn_own_minor, g_profile.vk_row_align_one, g_profile.offline_pages, g_profile.mali_copy_join, g_profile.app_pool == 0xCD500000u);
    }
    return 0;
}
'''


def tail():
    names = [n for n, _ in gen.LAYOUT]
    return names[names.index('drs_ctl') + 1:]


def filled():
    """GAME's profile of today, each field after drs_ctl set to its number (1 on), and where they begin"""
    b = bytearray(gen.build_profile_bytes(gen.gamepy.load(GAME)))
    base = len(b) - (4 * len(tail()) + 7 & ~7)
    for i in range(len(tail())): struct.pack_into('<I', b, base + 4 * i, i + 1)
    return b, base


def older(b, base, schema, missing):
    out = bytearray(b[:base])
    for i, n in enumerate(tail()):
        if n not in missing: out += b[base + 4 * i:base + 4 * i + 4]
    out += b'\0' * (-len(out) % 8)
    struct.pack_into('<I', out, 4, schema)
    return bytes(out)


class OlderProfiles(unittest.TestCase):
    def test_rows_are_the_released_layouts(self):   # each schema is the one the version's own tables gave, so a row that names a wrong field, or a layout changed another way, fails
        self.assertEqual([(v, s) for v, s, _ in gen.OLDER], [('1.7.2', 0xfc124e27), ('1.9.2', 0x4f6d7f8f), ('2.0.0', 0x10909994), ('2.0.3', 0x98dbf41a)])
        for v, schema, missing in gen.OLDER:
            self.assertEqual([n for n in tail() if n in missing], list(missing), v)   # ascending, all after drs_ctl
            known = gen.KNOWN - {gen.FIELD_MACRO[n] for n in missing}
            text = ','.join(sorted(known)) + '|' + '|'.join(f'{n}:{t}' for n, t in gen.LAYOUT if n not in missing)
            self.assertEqual(zlib.crc32(text.encode()) & 0xffffffff, schema, v)
            b, base = filled()
            self.assertEqual(len(older(b, base, schema, missing)), gen.older_size(missing), v)

    def test_the_app_has_the_same_list(self):
        rows = re.search(r'int\[\]\[\] OLDER = \{(.*)\};', (JAVA / 'build/GenericProfile.java').read_text(encoding='utf-8'))[1]
        self.assertEqual([(int(a, 16), int(n)) for a, n in re.findall(r'\{(0x\w+), (\d+)\}', rows)], [(s, gen.older_size(m)) for _, s, m in gen.OLDER])
        self.assertIn('GenericProfile.fits(c, titleId, own, true)', (JAVA / 'settings/ModsSection.java').read_text(encoding='utf-8'))   # Play's question goes by it too

    @unittest.skipUnless(CC, 'no C compiler')
    def test_the_host_reads_them(self):
        b, base = filled()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); files, want = [], []
            def case(data, line): files.append(d / f'{len(files)}.bin'); files[-1].write_bytes(data); want.append(line)
            show = ['cmd_reclaim_write', 'net_ipv4_literal', 'net_local_sockets', 'unorm_tie_rtne', 'ldn_device_disabled', 'movie_video_outputs', 'audio_follow_off', 'nvn_own_minor', 'vk_row_align_one', 'offline_pages', 'mali_copy_join']
            line = lambda missing: ' '.join([GAME] + ['0' if n in missing else str(tail().index(n) + 1) for n in show] + ['1'])
            case(bytes(b), line(()))
            for _, schema, missing in gen.OLDER:
                old = older(b, base, schema, missing)
                case(old, line(missing))
                case(old[:-8], 'refused')            # cut short
                case(old + b'\0' * 8, 'refused')     # longer
                bad = bytearray(old); struct.pack_into('<I', bad, 4, schema ^ 1); case(bytes(bad), 'refused')   # another schema of that size
                bad = bytearray(old); bad[0] ^= 1; case(bytes(bad), 'refused')
                bad = bytearray(old); bad[8:40] = b'x' * 32; case(bytes(bad), 'refused')   # the checks of today's files: a string without its end
            case(b'', 'refused')
            case(bytes(b[:8]), 'refused')
            (d / 'schema_stamp.h').write_text(gen.schema_stamp_h(), encoding='utf-8')
            (d / 't.c').write_text(HARNESS, encoding='utf-8')
            subprocess.run([CC, '-O1', '-Wall', '-Werror', '-Wno-deprecated-declarations', '-I', str(d), '-I', str(RT), str(d / 't.c'), str(RT / 'profile_rt.c'), '-o', str(d / 't.exe')], check=True)
            got = subprocess.run([str(d / 't.exe'), *map(str, files)], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(got, want)


if __name__ == '__main__': unittest.main()
