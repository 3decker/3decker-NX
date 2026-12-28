"""The shader objects of Shin'en's Switch 1 games in an SHN! resource (shader_split.py shn_nx1: FAST RMX's and Art of Balance's), on made-up resources, and FAST RMX's music buffers that name
their size in samples (dm/host/hle_audren_svc.c pcm16_size, DM_AUDREN_PCM_END)."""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import lz4.block

DM = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DM / 'gfx/tools'))
import shader_split as split  # noqa: E402

CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


def shader(stage, tag):
    ctl, code = bytearray(0x880), bytearray(0x100)
    ctl[:4] = split.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, len(ctl)); struct.pack_into('<I', ctl, 0x704, len(code))
    code[:4] = split.GFX_MAGIC; struct.pack_into('<I', code, 0x30, (1 if stage == 'vs' else 5) << 10 | 0x61); code[-1] = tag
    return stage, bytes(ctl), bytes(code)


def metadata(kind, programs):
    meta, data = bytearray(b'SCENE   ' + bytes(24)), bytearray(0x20)
    for stages in programs:
        h = len(meta); meta += (b'SHDR\x13\xa0\x33\x01' if kind == 'fast' else b'SHDRNX  ') + bytes(0xf8)
        table = len(meta); meta += bytes(0x50 * (len(stages) if kind == 'fast' else 2))
        if kind == 'fast': struct.pack_into('<I', meta, h + 0xc8, len(stages))
        struct.pack_into('<Q', meta, h + (0xe0 if kind == 'fast' else 0x28), table)
        for i, (_, ctl, code) in enumerate(stages):
            struct.pack_into('<QQ', meta, table + i * 0x50, len(data), len(meta))
            struct.pack_into('<II', meta, table + i * 0x50 + (0x44 if kind == 'fast' else 0x40), len(code), len(ctl))
            meta += ctl; data += code + bytes(0x30)
    return bytes(meta), bytes(data)


def resource(meta, data):
    out = bytearray(b'SHN!' + bytes(0x40))
    for at, raw in ((4, meta), (0x18, b'relocations'), (0x24, data)):
        packed = lz4.block.compress(raw, store_size=False)
        if len(packed) >= len(raw): packed = raw
        struct.pack_into('<III', out, at, len(out), len(packed), len(raw)); out += packed
    return bytes(out)


AUDIO = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
enum { DATA_MAX = 0x40000000 };
typedef struct { uint64_t addr, size; int32_t end; } rwb;
%s
int main(int argc, char **argv) {
    static int16_t pcm[960 * 2]; (void)argv; int on = argc > 1;
    for (int i = 0; i < 960; i++) pcm[2 * i] = pcm[2 * i + 1] = i < 480 ? 0 : 16384;
    rwb w = {(uint64_t)(uintptr_t)pcm, 1920, 960};                        /* FAST RMX: 960 stereo frames, size in samples */
    assert(pcm16_size(&w, 2) == (on ? 3840 : 1920) && pcm16_at(&w, 2, 1, 959) == (on ? 0.5f : 0.0f) && pcm16_at(&w, 2, 0, 960) == 0);
    w.size = 1918; assert(pcm16_size(&w, 2) == 1918);                     /* shorter than a sample a frame: cut as before */
    w.size = 3840; assert(pcm16_size(&w, 2) == 3840);
    w.size = 1000; assert(pcm16_size(&w, 1) == 1000 && pcm16_size(&w, 0x80000000u) == 1000 && pcm16_size(&w, 0) == 1000);
    return 0;
}
'''


class ShnSwitch1(unittest.TestCase):
    def test_both_kinds(self):
        a, b, c, d = shader('vs', 1), shader('ps', 2), shader('vs', 3), shader('ps', 4)
        for kind in ('fast', 'art'):
            found = []; split.scan_blob(resource(*metadata(kind, [[a, b], [c, d]])), '/menu/x.w3d', found)
            self.assertEqual([f[1:] for f in found], [a, b, c, d], kind)
            self.assertEqual(split.var_pairs(found), {(split.skey(*a[1:]), split.skey(*b[1:])), (split.skey(*c[1:]), split.skey(*d[1:]))})

    def test_damaged_and_empty(self):
        meta, data = metadata('fast', [[shader('vs', 1)]]); bad = bytearray(meta); struct.pack_into('<Q', bad, 0x20 + 0xe0, len(meta))
        with self.assertRaises(SystemExit): split.scan_blob(resource(bytes(bad), data), '/x', [])
        found = []; split.scan_blob(resource(b'TEXTURE ' * 8, data), '/x', found); self.assertEqual(found, [])

    @unittest.skipUnless(CC, 'no C compiler')
    def test_music_to_its_end(self):
        s = (DM / 'host/hle_audren_svc.c').read_text(encoding='utf-8')
        part = s[s.index('static uint64_t pcm16_size('):s.index('static int adpcm_step(')]
        with tempfile.TemporaryDirectory() as t:
            exe = Path(t) / 't.exe'; (Path(t) / 't.c').write_text(AUDIO % part, encoding='utf-8')
            subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-O1', '-o', str(exe), str(Path(t) / 't.c')], check=True)
            env = {k: v for k, v in os.environ.items() if k != 'DM_AUDREN_PCM_END'}
            subprocess.run([str(exe)], check=True, env=env)
            subprocess.run([str(exe), 'on'], check=True, env={**env, 'DM_AUDREN_PCM_END': '1'})

    def test_only_fast_rmx(self):
        self.assertEqual([p.parent.name for p in sorted((DM / 'games').glob('*/game.tsv')) if 'option.DM_AUDREN_PCM_END=on' in p.read_text(encoding='utf-8')], ['01009510001CA000'])


if __name__ == '__main__':
    unittest.main()
