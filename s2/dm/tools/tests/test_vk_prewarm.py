"""dm/tools/vk_prewarm.py: prewarm lists (dm/gfx/vk_android/vka_pwlist.h) merged into a profile's seed, each record once in first-seen order, lists of another key
layout refused; and dm/games/game.py seed, which compiles a profile's seed into the Android host's vk_prewarm_seed.h byte for byte."""
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools')); sys.path.insert(0, str(REPO / 'dm/games'))
import vk_prewarm  # noqa: E402

GSZ, LAYOUT = 1048, 0x1234abcd


def rec(kind, keys, klen=0, fill=0):
    keys = (list(keys) + [0] * 5)[:5]
    body = bytes([fill]) * klen + b'\0' * (((klen + 7) & ~7) - klen)
    return vk_prewarm.REC.pack(kind, 0, 0, 0, klen, *keys) + body


def lst(recs, layout=LAYOUT, gsz=GSZ, magic=vk_prewarm.MAGIC2):
    if magic == vk_prewarm.MAGIC1:
        return vk_prewarm.HDR1.pack(magic, gsz, len(recs)) + b''.join(recs)
    return vk_prewarm.HDR2.pack(magic, gsz, len(recs), layout, 0) + b''.join(recs)


class Formats(unittest.TestCase):
    def test_c_sizes(self):
        """The record and header as vka_pwlist.h lays them out (pwrec 48 bytes, pwhdr2 24)"""
        self.assertEqual(vk_prewarm.REC.size, 48)
        self.assertEqual(vk_prewarm.HDR2.size, 24)
        h = (REPO / 'dm/gfx/vk_android/vka_pwlist.h').read_text()
        self.assertIn('typedef struct { uint8_t kind, bad, inst[2]; uint32_t klen; uint64_t key[5]; } pwrec;', h)
        self.assertIn('typedef struct { char magic[8]; uint32_t gkey_size, n, layout, pad; } pwhdr2;', h)
        kinds = dict((int(v), k) for k, v in re.findall(r'VKA_PW_(GFX|CS|MESH) = (\d)', h))
        self.assertEqual(kinds, {0: 'GFX', 1: 'CS', 2: 'MESH'})

    def test_merge_order_and_dedupe(self):
        a, b, c, m = rec(0, [1, 2], 152, 7), rec(1, [3]), rec(0, [4, 5], 152, 9), rec(2, [6, 7, 8], 152, 1)
        out = vk_prewarm.merge([('one', lst([a, b])), ('two', lst([b, c, a, m]))])
        gsz, layout, recs = vk_prewarm.parse(out)
        self.assertEqual((gsz, layout), (GSZ, LAYOUT))
        self.assertEqual([r for r, _ in recs], [a, b, c, m])
        self.assertEqual([k for _, k in recs], [0, 1, 0, 2])
        self.assertIn('4 keys (1 compute, 1 mesh, 2 vertex)', vk_prewarm.show('x', out))

    def test_bad_flag_not_identity(self):
        a = rec(0, [1, 2], 16, 3); bad = bytearray(a); bad[1] = 1
        _, _, recs = vk_prewarm.parse(lst([a]))
        self.assertEqual(len(recs), 1)
        _, _, recs = vk_prewarm.parse(lst([bytes(bad)]))
        self.assertEqual(recs, [], 'a record marked bad is left out')

    def test_refusals(self):
        a = rec(0, [1], 16)
        with self.assertRaisesRegex(vk_prewarm.Error, 'key layout'):
            vk_prewarm.merge([('one', lst([a])), ('two', lst([a], layout=LAYOUT + 1))])
        with self.assertRaisesRegex(vk_prewarm.Error, 'NXVKPW1'):
            vk_prewarm.merge([('old', lst([a], magic=vk_prewarm.MAGIC1))])
        with self.assertRaisesRegex(vk_prewarm.Error, 'not a prewarm list'):
            vk_prewarm.parse(b'garbage garbage garbage garbage')
        with self.assertRaisesRegex(vk_prewarm.Error, 'runs past'):
            vk_prewarm.parse(lst([a])[:-8])

    def test_count_includes_bad_records_and_requires_complete_input(self):
        good = rec(1, [1])
        bad = bytearray(good)
        bad[1] = 1
        encoded = lst([bytes(bad), good])
        self.assertEqual(vk_prewarm.parse(encoded)[2], [(good, 1)])
        for removed in (1, len(good)):
            with self.assertRaisesRegex(vk_prewarm.Error, 'header runs past'):
                vk_prewarm.parse(encoded[:-removed])
        with self.assertRaisesRegex(vk_prewarm.Error, 'trailing bytes'):
            vk_prewarm.parse(lst([bytes(bad)]) + good)

    def test_cli_merge(self):
        with tempfile.TemporaryDirectory() as d:
            p1, p2, out = Path(d, 'a.keys'), Path(d, 'b.keys'), Path(d, 'out.keys')
            p1.write_bytes(lst([rec(1, [5])])); p2.write_bytes(lst([rec(1, [5]), rec(1, [6])]))
            r = subprocess.run([sys.executable, str(REPO / 'dm/tools/vk_prewarm.py'), 'merge', '-o', str(out), str(p1), str(p2)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(vk_prewarm.parse(out.read_bytes())[2]), 2)
            p2.write_bytes(lst([rec(1, [6])], layout=1))
            r = subprocess.run([sys.executable, str(REPO / 'dm/tools/vk_prewarm.py'), 'merge', '-o', str(out), str(p1), str(p2)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)


class KnownList(unittest.TestCase):
    MAP = 'x\t0\tvertex\t00000000000000aa\tf\nx\t0\tpixel\t00000000000000bb\tf\nx\t0\tcompute\t00000000000000cc\tf\n'
    HEAD = '# note\nbuild\tv1\tmain=' + '0' * 32 + '\n'

    def test_records(self):
        text = self.HEAD + 'state\t1\tcfmt0=37\tncolor=1\tatt0.mask=15\ndraw\t1\t00000000000000aa\t00000000000000bb\ncompute\t00000000000000cc\ncompute\t00000000000000cc\n'
        gsz, layout, recs = vk_prewarm.parse(vk_prewarm.known(text, self.MAP))
        self.assertEqual((gsz, layout, [k for _, k in recs]), (vk_prewarm.GKEY_SIZE, vk_prewarm.GKEY_LAYOUT, [0, 1]))
        body = recs[0][0][vk_prewarm.REC.size:]
        self.assertEqual((body[0], body[40], body[151]), (37, 1, 15))

    def test_refusals(self):
        for bad in ('draw\t1\t00000000000000aa\t00000000000000bb', 'compute\t00000000000000dd', 'compute\t00000000000000aa', 'state\t1\tnosuch=1', 'other\t1'):
            with self.assertRaises(vk_prewarm.Error, msg=bad): vk_prewarm.known(self.HEAD + bad + '\n', self.MAP)
        with self.assertRaises(vk_prewarm.Error): vk_prewarm.known('compute\t00000000000000cc\n', self.MAP)   # no build row

    def test_profiles_and_key_layout(self):
        """every profile's list is read whole by the host's own reader (vka_pwlist.h), whose key layout is the tool's; the field names are at the C struct's offsets"""
        import game
        src = r'''
#include "vka_pwlist.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    printf("%zu %zu %u", sizeof(vka_gkey), offsetof(vka_gkey, va), vka_pw_layout());
    vka_gkey k; memset(&k, 0, sizeof k); (void)k;
#define F(f) printf(" %zu", offsetof(vka_gkey, f));
    F(cfmt) F(dfmt) F(sfmt) F(ncolor) F(samples) F(topo) F(poly_mode) F(depth_clamp) F(a2c) F(logic_en) F(logic_op) F(gl_depth) F(fs_variant) F(alpha_func) F(gs_fx)
    F(vin_u) F(vin_s) F(tex_u) F(tex_s) F(att) F(att[0].src) F(att[0].dst) F(att[0].op) F(att[0].srca) F(att[0].dsta) F(att[0].opa) F(att[0].mask) F(att[1])
    printf("\n");
    for (int a = 1; a < argc; a++) {
        FILE *f = fopen(argv[a], "rb"); static uint8_t b[4 << 20]; size_t n = fread(b, 1, sizeof b, f), o; fclose(f);
        uint32_t want, got = 0; pwrec r; const uint8_t *kb; int ok, e = vka_pw_header(b, n, &o, &want);
        while (!e && got < want && vka_pw_next(b, n, &o, &r, &kb, &ok) && ok) got++;
        printf("%d %u %u %d\n", e, want, got, o == n);
    }
    return 0;
}
'''
        fields = ['cfmt0', 'dfmt', 'sfmt', 'ncolor', 'samples', 'topo', 'poly_mode', 'depth_clamp', 'a2c', 'logic_en', 'logic_op', 'gl_depth', 'fs_variant', 'alpha_func', 'gs_fx',
                  'vin_u', 'vin_s', 'tex_u0', 'tex_s0', 'att0.en', 'att0.src', 'att0.dst', 'att0.op', 'att0.srca', 'att0.dsta', 'att0.opa', 'att0.mask', 'att1.en']
        with tempfile.TemporaryDirectory() as d:
            files = []
            for g in game.all_games():
                b = game.known_list(g)
                self.assertEqual(bool(b), 'DM_VK_PREWARM_KNOWN' in (g.dir / 'game.tsv').read_text(encoding='utf-8'), g.id)   # the option and its list come together
                if b: files.append(str(Path(d, g.id))); Path(d, g.id).write_bytes(b)
            self.assertTrue(files)
            exe = str(Path(d) / 'r.exe')
            subprocess.run(['cc', '-std=gnu11', '-I', str(REPO / 'dm/gfx/vk_android'), '-x', 'c', '-', '-o', exe], input=src, text=True, check=True)
            out = subprocess.run([exe, *files], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual([int(x) for x in out[0].split()], [vk_prewarm.GKEY_SIZE, vk_prewarm.GKEY_DYNAMIC, vk_prewarm.GKEY_LAYOUT, *(vk_prewarm.STATE_FIELDS[f][0] for f in fields)])
        for name, line in zip(files, out[1:], strict=True):
            e, want, got, whole = map(int, line.split())
            self.assertEqual((e, got, whole), (0, want, 1), name)


class SeedHeader(unittest.TestCase):
    def test_header_bytes(self):
        """game.py seed: the profile's vk_prewarm.bin byte for byte, or an empty seed for a profile without one"""
        import game
        for g in game.all_games():
            text = game.seed_header(g)
            n = int(re.search(r'dm_vk_prewarm_seed_len = (\d+);', text).group(1))
            body = text.split('= {', 1)[1].split('};', 1)[0]
            vals = [int(x) for x in re.findall(r'\d+', body)]
            p = g.dir / game.SEED
            if p.is_file():
                self.assertEqual(bytes(vals[:n]), p.read_bytes(), g.id)
                vk_prewarm.parse(p.read_bytes(), str(p))   # readable (the C test t_android_pwlist checks its key layout against the host's)
            else:
                self.assertEqual(n, 0, g.id)


class BundledProgs(unittest.TestCase):
    def test_progs_merge_and_refusals(self):
        """vk_prewarm.py progs: device <cache>.progs files of any game build into one list, each program once in first-seen order; another title or a damaged
        file refused; the host's reader (vka_predict.h vkpr_progs_read, any build) takes the result"""
        def device(title, build, recs):
            body = b''.join(struct.pack('<5Q', *r) for r in recs)
            return vk_prewarm.PROGS.pack(vk_prewarm.PROGS_MAGIC, title.encode(), build.encode(), len(recs), 40, vk_prewarm.fnv(body)) + body
        t = '0400486024DEC000'
        a = device(t, 'build-a', [(1, 2, 0, 0, 0), (3, 4, 0, 0, 0)])
        b = device(t, 'build-b', [(3, 4, 0, 0, 0), (5, 0, 0, 0, 0), (0, 9, 0, 0, 0)])   # (a record with no first stage is not a declaration)
        out = vk_prewarm.progs(t, [('a', a), ('b', b)])
        n = (len(out) - vk_prewarm.PROGS.size) // 40
        self.assertEqual([struct.unpack_from('<Q', out, vk_prewarm.PROGS.size + 40 * i)[0] for i in range(n)], [1, 3, 5])
        with self.assertRaises(vk_prewarm.Error): vk_prewarm.progs('040077201BE50000', [('a', a)])
        with self.assertRaises(vk_prewarm.Error): vk_prewarm.progs(t, [('a', a[:-1] + bytes([a[-1] ^ 1]))])
        with self.assertRaises(vk_prewarm.Error): vk_prewarm.progs(t, [('a', a[:-8])])
        src = r'''
#include "vka_predict.h"
#include <stdio.h>
int main(int argc, char **argv) {
    static unsigned char b[1 << 16]; FILE *f = fopen(argv[1], "rb"); size_t n = fread(b, 1, sizeof b, f); fclose(f);
    vkpr_progs_hdr want; vkpr_progs_header(&want, "0400486024DEC000", "any");
    printf("%lld\n", (long long)vkpr_progs_read(b, n, &want, 1));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'p.bin').write_bytes(out)
            subprocess.run(['cc', '-std=gnu11', '-I', str(REPO / 'dm/gfx/vk_android'), '-x', 'c', '-', '-o', str(Path(d) / 'r')], input=src, text=True, check=True)
            self.assertEqual(subprocess.run([str(Path(d) / 'r'), str(Path(d) / 'p.bin')], capture_output=True, text=True, check=True).stdout.strip(), '3')

if __name__ == '__main__':
    unittest.main()
