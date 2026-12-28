#!/usr/bin/env python3
"""AST / ALD a[Ra + addr] without the physical bit (77), in hand-encoded Ampere programs through the offline translator (dmsh_xlate, arch sm86): each component goes to
word (Ra + addr - 0x80) / 4 + i of the user attributes, which are one array then. Welcome Tour's 0b9e5d475e9afd21 stores this way.
Needs DMSH_TEST_XLATE (the translator) like the other translator tests; spirv-val (SPIRV_VAL or on PATH) checks the module when there is one. No game inputs are used."""
import json, os, shutil, struct, subprocess, tempfile, unittest
from pathlib import Path

RZ, CTL = 255, (1 << 41) | (7 << 46) | (7 << 49)
AST, ALD = 0x322, 0x321
OP_CONSTANT, OP_DECORATE, OP_VARIABLE, OP_ACCESS_CHAIN, OP_TYPE_ARRAY, OP_TYPE_POINTER = 43, 71, 59, 65, 28, 32
OUTPUT, INPUT, LOCATION = 3, 1, 30
VAL = os.environ.get('SPIRV_VAL') or shutil.which('spirv-val')


def inst(hi, lo): return struct.pack('<QQ', lo & (1 << 64) - 1, hi)


def attribute(op, addr, count, rd=0, ra=RZ, rb=0, patch=0):
    """AST a[Ra + addr], Rb.. / ALD Rd.., a[Ra + addr], vertex Rb: count words"""
    return inst(CTL | RZ | (count - 1) << 10 | patch << 12, op | 0x7000 | rd << 16 | ra << 24 | rb << 32 | addr << 40)


def program(*insts): return bytes(0x80) + b''.join(insts) + inst(0x000fea0003800000, 0x794d)


def parse(spv):
    w = struct.unpack(f'<{len(spv) // 4}I', spv); ops, i = {}, 5
    while i < len(w):
        n = max(1, w[i] >> 16); ops.setdefault(w[i] & 0xffff, []).append(list(w[i + 1:i + n])); i += n
    return ops


INDEX = attribute(ALD, 0x80, 1, rd=4)   # R4 = a[0x80], a value the translator cannot know


@unittest.skipUnless(os.environ.get('DMSH_TEST_XLATE'), 'set DMSH_TEST_XLATE to the offline translator')
class AttributeIndex(unittest.TestCase):
    def run_job(self, code, stage='vs'):
        d = tempfile.mkdtemp(prefix='ampere_attr_'); self.addCleanup(shutil.rmtree, d, True)
        work = Path(d); (work / 'k.bin').write_bytes(code)
        (work / 'jobs.json').write_text(json.dumps([dict(key='k', code=str(work / 'k.bin'), arch='sm86', stage=stage, tex={}, img={}, attr={}, fout={}, debug=True, subgroup_size=64, ssbo_align=64, gs_passthrough=False)]))
        return subprocess.run([os.environ['DMSH_TEST_XLATE'], str(work / 'jobs.json'), d], capture_output=True, text=True), work

    def refused(self, code, text):
        r, work = self.run_job(code)
        self.assertNotEqual(r.returncode, 0); self.assertIn(text, r.stderr); self.assertFalse((work / 'k.spv').exists())

    def indexed(self, ops, storage):
        """The run-time indexed (vector, element) pairs into the array variable of a storage class"""
        constants = {c[1] for c in ops[OP_CONSTANT]}; arrays = {a[0] for a in ops.get(OP_TYPE_ARRAY, [])}
        pointers = {p[0] for p in ops[OP_TYPE_POINTER] if p[1] == storage and p[2] in arrays}
        at0 = {d[0] for d in ops[OP_DECORATE] if d[1:] == [LOCATION, 0]}
        variables = {v[1] for v in ops[OP_VARIABLE] if v[0] in pointers and v[1] in at0}
        self.assertEqual(len(variables), 1)
        return [tuple(c[3:]) for c in ops[OP_ACCESS_CHAIN] if c[2] in variables and not set(c[3:]) <= constants]

    def test_store(self):
        for count in (1, 2, 4):
            r, work = self.run_job(program(INDEX, attribute(AST, 0x90, count, ra=4, rb=8)))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if VAL:
                v = subprocess.run([VAL, '--target-env', 'vulkan1.3', str(work / 'k.spv')], capture_output=True, text=True); self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
            pairs = self.indexed(parse((work / 'k.spv').read_bytes()), OUTPUT)
            self.assertEqual((len(pairs), len(set(pairs))), (count, count))   # every word has its own address

    def test_refused(self):
        self.refused(program(INDEX, attribute(AST, 0x70, 4, ra=4, rb=8)), 'AST with an offset register and the address 0x70')
        self.refused(program(INDEX, attribute(AST, 0x80, 1, ra=4, rb=8, patch=1)), 'of a patch')
        self.refused(program(INDEX, attribute(ALD, 0x80, 1, rd=5, ra=4)), 'ALD of a vertex input')


if __name__ == '__main__':
    unittest.main()
