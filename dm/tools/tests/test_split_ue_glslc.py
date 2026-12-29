"""shader_split on the pak layout of ACE COMBAT 7 (Unreal Engine 4.18: a version 4 pak, Zlib blocks): the shaders inline in the cooked packages, and trueSKY's whole GLSLC outputs that are entries of
their own (.nvn). The outputs are read for the games listed (UE_GLSLC_GAMES) alone, so that no other game's shaders change, and their sound banks are left unread. The search for inline shaders
looks at the first decoded bytes before it inflates a stream. After seedds/nxnative d8470df7 (MIT). No game files needed: a synthetic pak."""
import hashlib
import os
import struct
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
import fuzz_shader_split as fz   # noqa: E402  its synthetic stages, and shader_split with a profile
ss = fz.ss
import uepak   # noqa: E402  beside shader_split.py

AC7, OTHER = '0100E3401D660000', '01006C300E9F0000'
SKY = 'Engine/Plugins/TrueSkyPlugin/shaderbin/nvn/clouds.nvn'
MATERIAL = 'Nimbus/Content/Materials/M_Sky.uexp'
BLOCK = 0x10000


def lslg(stage, ctl, code):
    return b'LSLG' + {'vs': b'SV', 'ps': b'SP'}[stage] + bytes(20) + struct.pack('<I', len(code)) + code + struct.pack('<I', len(ctl)) + ctl + bytes(24)


def inline(*recs):
    """A cooked package's shader code arrays: i32 length, then a zlib stream; or the record as it is"""
    out = b'package data'
    for r, packed in recs:
        r = zlib.compress(r) if packed else r
        out += struct.pack('<i', len(r)) + r + b'\1'
    return out


def fstr(s): return struct.pack('<i', len(s) + 1) + s.encode() + b'\0'


def pak(path, files):
    """A version 4 pak with every file in Zlib blocks (their offsets count from the file's start)"""
    body, index = b'', fstr('../../../') + struct.pack('<i', len(files))
    for name, raw in files.items():
        off, blocks = len(body), [zlib.compress(raw[i:i + BLOCK]) for i in range(0, len(raw), BLOCK)]
        at, spans = off + 53 + 4 + 16 * len(blocks), b''
        for b in blocks: spans += struct.pack('<qq', at, at + len(b)); at += len(b)
        data = b''.join(blocks)
        entry = struct.pack('<qqqi', off, len(data), len(raw), 1) + hashlib.sha1(data).digest() + struct.pack('<i', len(blocks)) + spans + struct.pack('<BI', 0, BLOCK)
        body += entry + data; index += fstr(name) + entry
    path.write_bytes(body + index + struct.pack('<BIIQQ', 0, uepak.PAK_MAGIC, 4, len(body), len(index)) + hashlib.sha1(index).digest())


class AceCombat7(unittest.TestCase):
    def split(self, game, files):
        """({member: [stage]}, members read)"""
        read = []
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'Nimbus-Switch.pak'; pak(p, files); out = []
            with mock.patch.object(ss, 'GAME', SimpleNamespace(id=game)), mock.patch.object(ss, '_PAKS', {}) as paks:
                jobs, taken = ss.ue_legacy_jobs([(str(p), p.name)])
                self.assertEqual(taken, {str(p)})
                for path, rel, (tag, names) in jobs:
                    self.assertEqual(tag, ss.UE_LEGACY); read += names
                    self.assertIsNone(ss.ue_legacy_shaders(path, rel, names, out))
                for x in paks.values(): x.f.close()
        got = {}
        for label, stage, ctl, code in out:
            self.assertIn((ctl, code), (fz.VS, fz.PS))
            got.setdefault(label.split('#')[1], []).append(stage)
        return got, set(read)

    def files(self):
        return {MATERIAL: inline((lslg('vs', *fz.VS), True), (lslg('ps', *fz.PS), False)), SKY: fz.glslc([fz.VS, fz.PS]),
                'Nimbus/Content/WwiseAudio/Voice.bnk': bytes(3 * BLOCK), 'Nimbus/Content/WwiseAudio/Voice.pck': bytes(100)}

    def test_inline_shaders_and_standalone_outputs(self):
        got, read = self.split(AC7, self.files())
        self.assertEqual({k: sorted(v) for k, v in got.items()}, {MATERIAL: ['ps', 'vs'], SKY: ['ps', 'vs']})
        self.assertEqual(read, {MATERIAL, SKY}, 'the sound banks hold no shader: not read')

    def test_the_stages_of_an_output_stay_a_pair(self):
        out = []
        with mock.patch.object(ss, 'GAME', SimpleNamespace(id=AC7)): ss.ue_inline_shaders(fz.glslc([fz.VS, fz.PS]), '/x.pak#' + SKY, out)
        want = []
        want += ss.glslc_shaders(fz.glslc([fz.VS, fz.PS]), '/x.pak#' + SKY)
        self.assertEqual(out, want)
        self.assertEqual(ss.var_pairs(out), ss.var_pairs(want))

    def test_another_game_reads_what_it_read(self):
        got, read = self.split(OTHER, self.files())
        self.assertEqual(set(got), {MATERIAL})
        self.assertEqual(read, set(self.files()))

    def test_only_a_whole_entry_is_an_output(self):
        with mock.patch.object(ss, 'GAME', SimpleNamespace(id=AC7)):
            for d in (fz.glslc([fz.VS]) + b'\0', b'\0' + fz.glslc([fz.VS]), fz.glslc([fz.VS])[:-1], b'\x91\x68\x86\x19'):
                out = []; ss.ue_inline_shaders(d, '/x', out); self.assertEqual(out, [])

    def test_other_streams_are_not_inflated_whole(self):
        """A stream of another kind, with a length in front that covers the rest of a large file, at every few bytes: each used to be copied and inflated whole"""
        noise = struct.pack('<i', 0) + zlib.compress(b'sound' * 40)
        n = 24 << 20; d = bytearray(n); step = 4096
        for i in range(0, n - step, step):
            d[i:i + len(noise)] = noise; struct.pack_into('<i', d, i, n - i - 4 - step)
        rec = inline((lslg('ps', *fz.PS), True)); d += rec
        out, t = [], time.time()
        ss.ue_inline_shaders(bytes(d), '/x', out)
        self.assertEqual([(s, c, k) for _, s, c, k in out], [('ps', *fz.PS)])
        self.assertLess(time.time() - t, 20)


if __name__ == '__main__':
    unittest.main()
