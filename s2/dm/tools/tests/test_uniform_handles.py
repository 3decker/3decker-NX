#!/usr/bin/env python3
"""A compute shader's image handle loaded from a uniform buffer's address (c[0] + 0x210) is resolved to that buffer's word with the job's uniform_handles, and only with it
(BindlessElimination.cs UniformHandleWord; the profile key shader_uniform_handles). A synthetic shader, no game file. Needs DMSH_TEST_XLATE (dmsh_xlate) or a dotnet on PATH"""
import json, os, re, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path

DM = Path(__file__).resolve().parents[2]
RYU = DM / 'third_party/ryujinx/src/Ryujinx.Graphics.Shader'
DLL = DM / 'gfx/tools/dmsh_xlate_bin/dmsh_xlate.dll'
XLATE = [os.environ['DMSH_TEST_XLATE']] if os.environ.get('DMSH_TEST_XLATE') else [shutil.which('dotnet'), '--roll-forward', 'Major', str(DLL)] if shutil.which('dotnet') else None


def shader(slot=0, word=8):
    table = (RYU / 'Decoders/InstTable.cs').read_text(encoding='utf-8-sig')
    def base(name): return int(re.search(r'Add\("([01x]{64})", InstName\.' + name + r'\s*,', table)[1].replace('x', '0'), 2)
    def mov(reg, value): return base('Mov32i') | value << 20 | 7 << 16 | 15 << 12 | reg
    code = [mov(0, 0), mov(1, 0), mov(3, 1),
            base('Ldc') | 5 << 48 | (0x210 + 16 * slot) << 20 | 7 << 16 | 255 << 8 | 4]   # LDC.64 R4, c[0][0x210 + 16 slot]: the uniform buffer's address
    code += [base('Ldg') | 4 << 48 | 1 << 45 | 4 * word << 20 | 7 << 16 | 4 << 8 | 4,   # LDG.E R4, [R4 + 4 word]: the handle
             base('SuredB') | 4 << 39 | 2 << 33 | 2 << 24 | 7 << 16 | 3,                # SURED.B.ADD.U32 on a 2D image
             base('Exit') | 7 << 16 | 15]
    words = []
    for i, c in enumerate(code):
        if i % 3 == 0: words.append(0)   # Maxwell's scheduling word
        words.append(c)
    return struct.pack('<%dQ' % len(words), *words)


@unittest.skipUnless(XLATE, 'set DMSH_TEST_XLATE to the offline translator, or put dotnet on PATH')
class UniformHandles(unittest.TestCase):
    def run_job(self, code, **extra):
        with tempfile.TemporaryDirectory(prefix='uniform_handles_') as d:
            work = Path(d); (work / 'k.bin').write_bytes(code)
            (work / 'jobs.json').write_text(json.dumps([dict(key='k', stage='cs', code=str(work / 'k.bin'), tex={}, img={}, attr={}, fout={}, local=[1, 1, 1], debug=True, **extra)]))
            r = subprocess.run([*XLATE, str(work / 'jobs.json'), d], capture_output=True, text=True)
            spv = work / 'k.spv'
            return r.stdout + r.stderr, spv.read_bytes() if spv.exists() else None

    def test_only_with_the_key(self):
        for align in ({}, {'ssbo_align': 64}):   # the Mac's exact binding, and Android's aligned one
            with self.subTest(align=align):
                log, spv = self.run_job(shader(), **align)
                self.assertIsNone(spv, log); self.assertIn('statically resolved', log)
                log, spv = self.run_job(shader(), uniform_handles=True, **align)
                self.assertIsNotNone(spv, log)

    def test_the_word_names_the_image(self):
        out = {(s, w): self.run_job(shader(s, w), uniform_handles=True, ssbo_align=64) for s, w in ((0, 8), (0, 9), (1, 8))}
        names = {k: set(re.findall(rb'cp_i_[0-9A-Za-z_]+', v[1] or b'')) for k, v in out.items()}
        self.assertTrue(all(names.values()), out)
        self.assertEqual(len({frozenset(n) for n in names.values()}), 3, names)   # another word or another uniform buffer is another image

    def test_a_job_without_such_a_load_is_the_same(self):
        plain = struct.pack('<2Q', 0, 0xe30000000007000f)
        self.assertEqual(self.run_job(plain)[1], self.run_job(plain, uniform_handles=True)[1])


if __name__ == '__main__':
    unittest.main()
