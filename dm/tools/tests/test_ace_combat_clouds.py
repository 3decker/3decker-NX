"""3DECKER-NX: ACE COMBAT 7's clouds: a texture slot a shader only asks the size of is 2D for the translator unless the profile's table says its type (shader_facts_manual.tsv), which changes that title alone.
A synthetic shader; DMSH_TEST_XLATE (dmsh_xlate or dmsh_xlate.dll) runs it through the translator"""
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
GAMES = ('0100E3401D660000', '010039301B7E0000')


def facts(game):
    rows = [l.split('\t', 1) for l in (ROOT / 'dm/games' / game / 'shader_facts_manual.tsv').read_text(encoding='utf-8').splitlines() if l and l[0] != '#']
    return {k: json.loads(v) for k, v in rows}


class Clouds(unittest.TestCase):
    def test_both_editions_name_the_volume(self):
        for g in GAMES: self.assertEqual(facts(g), {k: {'tex': {'131': '3d'}} for k in ('1ab0afe629408955', '47617f333997d188')})

    @unittest.skipUnless(os.environ.get('DMSH_TEST_XLATE'), 'set DMSH_TEST_XLATE to the translator')
    def test_the_size_is_asked_of_a_volume(self):
        table = (ROOT / 'dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Decoders/InstTable.cs').read_text(encoding='utf-8')
        base = lambda n: int(re.search(r'Add\("([01x]{64})", InstName\.' + n + r'\s*,', table)[1].replace('x', '0'), 2)
        mov = lambda rd, v: base('Mov32i') | v << 20 | 7 << 16 | 15 << 12 | rd
        ins = [mov(0, 0), mov(1, 0), mov(5, 0), base('Txq') | (0x180 // 4) << 36 | 4 << 31 | 1 << 22 | 7 << 16 | 5 << 8 | 8,   # txq r8, depth, texture c[2][0x180]: separate slot 131
               base('Suatom') | 0x48 << 36 | 3 << 33 | 8 << 20 | 7 << 16 | 255, base('Exit') | 7 << 16 | 15]             # an atomic on image 0 keeps the value
        words = []
        for i, x in enumerate(ins): words += ([0] if i % 3 == 0 else []) + [x]
        tool = os.environ['DMSH_TEST_XLATE']; cmd = ['dotnet', tool] if tool.endswith('.dll') else [tool]; types = {}
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'k.bin').write_bytes(struct.pack(f'<{len(words)}Q', *words)); jobs = []
            for name, tex in (('without', {}), ('with', facts(GAMES[0])['1ab0afe629408955']['tex'])):
                jobs.append(dict(key=name, stage='cs', code=str(Path(d, 'k.bin')), tex=tex, img={'0': dict(type='2d', fmt='R32Uint')}, local=[1, 1, 1], debug=True))
            Path(d, 'jobs.json').write_text(json.dumps(jobs))
            r = subprocess.run([*cmd, str(Path(d, 'jobs.json')), d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for j in jobs: types[j['key']] = [t['type'] & 0xff for t in json.loads(Path(d, j['key'] + '.res.json').read_text())['textures']]
        self.assertEqual(types, {'without': [3], 'with': [4]})   # SamplerType: Texture2D, Texture3D


if __name__ == '__main__': unittest.main()
