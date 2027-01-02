"""The profile key address_space (dm/games/README.md): the address space type the game's NPDM declares. With 39 the host gives the alias region the Switch's own 64 GB,
reserved without commit, on Android and the Mac (dm/host/guest_layout.h, hle_svc.c mem_init_once); the heap and stack regions stay as the profile has them and the block grows
by the difference. Without the key (or with 36) the alias region is the profile's mem_alias, as before. DM_ALIAS_SIZE sets the size for one run over both.

Checked here: game.py's values and macro, the macro for every real profile, the generic host's runtime profile field (gen_runtime_profile.py), the size rule itself
(dm/host/tests/t_guest_layout.c, compiled and run), and that the shared host code which needs the alias region's range takes the run's region (dm_guest_alias_range), not the
profile's mem_alias."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / 'dm/games/game.py'
GEN = ROOT / 'dm/peanuts/profile/gen_runtime_profile.py'
HOST = ROOT / 'dm/host'
SET = {t: 39 for t in ('010034500641A000', '010039B015CB6000', '01004F8006A78000', '01007390285AE000', '0100BA101712A000', '01008D4007A1E000', '0100DE70085E8000', '0100005027A18000', '010001000EB0C000', '010003000E146000', '010004401BFDE000', '010009E0263CA000', '01000A101E9DA000', '01000AF015596000', '01000B202041A000', '01000BD00CE64000', '01000BF0152FA000', '01000D20140F0000', '01000D500D08A000', '01000DF01234A000', '01000E10133B2000', '01000F5014620000', '010014C011146000', '010014E017B14000', '0100153014544000', '010015401F89E000', '01001AB0140F2000', '01001B90277BE000', '01001BE01908C000', '01001C500E72E000', '01001CC00FA1A000', '01001E30126A0000', '0100210019428000', '010026800E304000', '0100273018D70000', '010029A0250DE000', '01002C0008E52000', '010030B01DC52000', '0100316025376000', '0100317013770000', '010033500B7B6000', '0100367012A7E000', '0100394011C30000', '01003AD01D316000', '01003B0012DC2000', '01003CE018AF6000', '01003DA010E8A000', '01003DC0144B6000', '010040601FFDE000', '010040701B948000', '010040A01407E000', '0100429011144000', '0100434022E6A000', '010043B013C5C000', '010044700DEB0000', '010044700DEB0001', '0100453019AA8000', '010045B018EC2000', '010048F0195E8000', '0100496004194000', '010049901D704000', '01004C80299B6000', '01004CC023582000', '0100500012AB4000', '010054400D2E6000', '0100544020572000', '0100582010AE0000', '01005A700ECF8000', '01005E100A4F0000', '01005EA01C0FC000', '01005EA01C0FC001', '01005F0017566000', '0100626011656000', '0100643002136000', '010065001E400000', '01006560184E6000', '010065A01CFB6000', '010067300059A000', '010068201A48C000', '01006A800016E000', '01006C5012DCE000', '01006C5015E84000', '01006C600E46E000', '01006E0022D04000', '01006EB012FEC000', '010074F013262000', '010075001CDAA000', '010075D00E8BA000', '010077C01769C000', '0100781020710000', '01007A3009184000', '01007BA01B9B2000', '01007CD01FAE0000', '01007E301AA90000', '01007F200B0C0000', '010082501B6E4000', '010083A016192000', '0100854015868000', '010085500D5F6000', '0100855015500000', '010086C00AF7C000', '010087701B092000', '01008C8012920000', '01008D0016AF4000', '01008E200C5C2000', '01009040091E0000', '010090F00A76A000', '010091201A3F2000', '010091B022A8A000', '010093C01F256000', '01009510001CA000', '0100956016464000', '010096801809A000', '010099F013898000', '01009B500007C000', '01009B50139A8000', '01009E701356A000', '01009FB0172F4000', '0100A00026D70000', '0100A0902789A000', '0100A23026CF6000', '0100A4B012D72000', '0100A650179CA000', '0100A9501759E000', '0100A9800E9B4000', '0100AA400A238000', '0100AA50140CA000', '0100AA80194B0000', '0100ABA02501A000', '0100AE0003424000', '0100B0500FE4E000', '0100B12017F0A000', '0100B1600E9AE000', '0100B2301F4A8000', '0100B36008F90000', '0100B4001E0E6000', '0100B4001F81C000', '0100B41013C82000', '0100B62017E68000', '0100B87017D94000', '0100BB8017F24000', '0100BD400DC52000', '0100BE300FF62000', '0100BE6015772000', '0100BE7013E06000', '0100BF70140EE000', '0100C2500FC20000', '0100C2801CFB8000', '0100C3A017834000', '0100C6000EEA8000', '0100C8B00C4AE000', '0100CBB027BA4000', '0100CD3010AE2000', '0100CD301354E000', '0100CDC00D8D6000', '0100CF401A98E000', '0100CF5010FEC000', '0100D1A01D7BA000', '0100D250083B4000', '0100D39012C1A000', '0100D4A00B284000', '0100D4F01ABF2000', '0100D680194B2000', '0100D810170D0000', '0100D830204E0000', '0100D90020486000', '0100DA30189CA000', '0100DC701A388000', '0100DCD01525A000', '0100DF200B24C000', '0100DF301FA3C000', '0100E1700C31C000', '0100E2E0152E4000', '0100E5E01C098000', '0100E66010ADE000', '0100E6701DF4E000', '0100EAE003A5A000', '0100EC800800C000', '0100ED9018F3E000', '0100EDF00E306000', '0100EE40143B6000', '0100F19006E04000', '0100F3100DA46000', '0100F4001E3A0000', '0100FA401961E000', '0100FBD00F5F6000', '0100FC60185AE000', '0100FDE0228C6000')}   # title ID: the address_space its profile states
ID = '0100000000F0F000'
TSV = ('title_id\t' + ID + '\nname\tTest\nprogram_id\t' + ID + '\nmodules\tmain\nromfs_marker\tromfs.img\n'
       'mem_reserve\t0x100000\nmem_alias\t0x100000\nmem_stack\t0x100000\napp_pool\t0x100000\n')


def header(rows=None, title=ID):
    """(exit code, output, the DM_GAME_ADDRESS_SPACE lines) of game.py header: a synthetic profile with these rows, or a real one (rows None)"""
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ)
        if rows is not None:
            Path(d, title).mkdir()
            (Path(d, title) / 'game.tsv').write_text(TSV + rows, encoding='utf-8', newline='')
            env['DM_GAMES_DIR'] = d
        out = Path(d, 'game.h')
        r = subprocess.run([sys.executable, str(GAME), 'header', title, str(out)], env=env, capture_output=True, text=True)
        lines = [ln.split('//')[0].strip() for ln in out.read_text(encoding='utf-8').splitlines() if 'DM_GAME_ADDRESS_SPACE' in ln] if out.exists() else []
    return r.returncode, (r.stderr + r.stdout).strip(), lines


class GameKey(unittest.TestCase):
    def test_unset_is_not_stated(self):
        self.assertEqual(header('')[::2], (0, ['#define DM_GAME_ADDRESS_SPACE 0u']))

    def test_values(self):
        self.assertEqual(header('address_space\t39\n')[::2], (0, ['#define DM_GAME_ADDRESS_SPACE 39u']))
        self.assertEqual(header('address_space\t36\n')[::2], (0, ['#define DM_GAME_ADDRESS_SPACE 36u']))

    def test_rejected(self):
        for v in ('32', '64', '0x27', 'on'):
            rc, out, _ = header(f'address_space\t{v}\n')
            self.assertNotEqual(rc, 0, v)
            self.assertIn('address_space must be 36 or 39', out, v)

    def test_real_profiles(self):
        titles = sorted(p.name for p in (ROOT / 'dm/games').iterdir() if re.fullmatch(r'[0-9A-F]{16}', p.name) and (p / 'game.tsv').exists())
        self.assertGreater(len(titles), 100)
        for t in titles:
            rc, out, lines = header(None, t)
            self.assertEqual(rc, 0, f'{t}: {out}')
            self.assertEqual(lines, [f'#define DM_GAME_ADDRESS_SPACE {SET.get(t, 0)}u'], t)


READ = r'''
#include "profile_rt.h"
#include <stdio.h>
int main(int argc, char **argv) {   // the field at its offset in the host's own struct, from a profile.bin the generator wrote
    static unsigned char b[sizeof(dm_game_profile_t)]; FILE *f = fopen(argv[1], "rb");
    if (!f || fread(b, 1, sizeof b, f) != sizeof b) return 2;
    printf("%u\n", ((const dm_game_profile_t *)b)->address_space); return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class RuntimeProfile(unittest.TestCase):   # the generic host's profile.bin carries the value (gen_runtime_profile.py; all fields: check-runtime-profile.sh)
    def test_value(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d, 'read.c'); c.write_text(READ, encoding='utf-8', newline='')
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-I', str(GEN.parent), '-o', str(Path(d, 'read')), str(c)], check=True)
            for title in sorted(SET)[:1] + ['01007EF00011E000']:   # (Breath of the Wild: a 36-bit NPDM, no row: the profile's alias region)
                out = Path(d, title + '.bin')
                subprocess.run([sys.executable, str(GEN), 'profile', title, str(out)], check=True, capture_output=True)
                got = subprocess.run([str(Path(d, 'read')), str(out)], check=True, capture_output=True, text=True).stdout
                self.assertEqual(int(got), SET.get(title, 0), title)


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class SizeRule(unittest.TestCase):   # guest_layout.h over the profile's sizes, the key, the platform and DM_ALIAS_SIZE
    def test_rule(self):
        with tempfile.TemporaryDirectory() as d:
            b = Path(d, 't_guest_layout')
            subprocess.run(['cc', '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror', '-o', str(b), str(HOST / 'tests/t_guest_layout.c')], check=True)
            r = subprocess.run([str(b)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)


class RunRegion(unittest.TestCase):   # the host's partition and the code that needs the alias region's range agree on it
    def test_partition_uses_the_rule(self):
        src = (HOST / 'hle_svc.c').read_text(encoding='utf-8')
        self.assertRegex(src, r'guest_alias\(RESERVE, DM_GAME_MEM_ALIAS, DM_GAME_ADDRESS_SPACE, PLAT_IOS, as, pg\)')
        self.assertRegex(src, r'void dm_guest_alias_range\(uint64_t \*base, size_t \*cap\)')

    def test_no_profile_size_for_the_range(self):   # a run's alias region is its own (address_space 39, DM_ALIAS_SIZE), not the profile's mem_alias
        for f in ('hle_cheats.c',):
            src = (HOST / f).read_text(encoding='utf-8')
            self.assertNotIn('DM_GAME_MEM_ALIAS', src, f)
            self.assertIn('dm_guest_alias_range', src, f)


if __name__ == '__main__':
    unittest.main()
