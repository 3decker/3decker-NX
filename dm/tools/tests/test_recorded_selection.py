"""A profile's selected set (shader_seen.tsv) holds every shader of the pipelines players recorded (pso_manifest.tsv), and only a profile whose map is far larger than what
play reaches has one: FINAL FANTASY VI prepared 114 of its 3,753 shaders, and a draw with any other was skipped. No game files needed."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / p) for p in ('dm/tools', 'dm/gfx/tools', 'dm/games', 'scripts')]
import recorded_programs as rp  # noqa: E402
LARGE = 50000   # shaders of a map: below it a phone prepares them all in some minutes


def stages(profile):
    with open(profile / 'shader_map.tsv', encoding='utf-8') as f:
        return {c[3]: c[2] for c in (l.split('\t', 4) for l in f) if len(c) > 3 and re.fullmatch(r'[0-9a-f]{16}', c[3])}


def recorded(profile):
    """The keys the R, C and P rows name, each with its stage (pso_skey: the vertex shader's name in the first 24 bytes, the pixel shader's in the next)"""
    out = {}
    p = profile / 'pso_manifest.tsv'
    for l in p.read_text(encoding='utf-8').splitlines() if p.is_file() else ():
        if l.startswith('C\t'): out[l.split('\t')[1][:16]] = 'compute'
        if l.startswith('P\t'):   # a program alone (recorded_programs.py)
            c = l.split('\t'); out[c[1]] = 'vertex'
            if c[2] != '-': out[c[2]] = 'pixel'
        if not l.startswith('R\t'): continue
        b = bytes.fromhex(l[2:].strip())
        for at, stage in ((0, 'vertex'), (24, 'pixel')):
            name = b[at:at + 24].rstrip(b'\0').decode('ascii')
            if name.endswith('_b'): out[name[:16]] = stage
    return out


class RecordedSelection(unittest.TestCase):
    def test_selected_profiles(self):
        found = 0
        for seen_tsv in sorted([*REPO.glob('dm/games/*/shader_seen.tsv'), *REPO.glob('s2/dm/games/*/shader_seen.tsv')]):
            with self.subTest(seen_tsv.parent.name):
                found += 1
                stage = stages(seen_tsv.parent)
                rows = [l.split('\t') for l in seen_tsv.read_text(encoding='utf-8').splitlines() if re.match(r'[0-9a-f]{16}\b', l)]
                seen = {r[0] for r in rows}
                self.assertEqual(len(seen), len(rows), 'a key twice')
                self.assertLessEqual(seen, stage.keys(), 'a selected key the map lacks is left out in silence')
                self.assertFalse([r for r in rows if len(r) > 1 and r[1] != stage[r[0]]], 'the wrong stage')
                self.assertGreater(len(stage), LARGE, 'a small map needs no selection')
                self.assertFalse(sorted(k for k in recorded(seen_tsv.parent) if k in stage and k not in seen)[:5], 'recorded in play, not prepared')
        self.assertGreater(found, 3)

    def test_the_lists_taken_from_nxnative(self):
        for title, programs in (('010044500C182000', 200), ('0100AA001415E000', 400), ('0100AA201415C000', 150), ('0100CAA026246000', 80), ('0400245021D2C000', 10000)):
            with self.subTest(title):
                d = REPO / 'dm/games' / title; stage = stages(d); keys = recorded(d)
                self.assertGreater(len(keys), programs)
                self.assertFalse([k for k, s in keys.items() if stage.get(k) != s][:5], 'a row of a shader the map lacks')

    def test_p_rows(self):
        games = total = 0
        for m in sorted(REPO.glob('dm/games/*/pso_manifest.tsv')):
            text = m.read_text(encoding='utf-8')
            if rp.MARK not in text: continue
            with self.subTest(m.parent.name):
                d = m.parent; rows = [l for l in text.splitlines() if l.startswith('P\t')]; games += 1; total += len(rows)
                self.assertTrue(0 < len(rows) <= rp.CAP); self.assertEqual(len(set(rows)), len(rows), 'a row twice')
                self.assertFalse([r for r in rows if not re.fullmatch(r'P\t[0-9a-f]{16}\t([0-9a-f]{16}|-)(\t[0-9]{1,3}(\t1)?)?', r)][:3])
                if not (d / 'shader_map.tsv').is_file(): self.assertNotIn('no NVN shaders', (d / 'game.tsv').read_text(encoding='utf-8')); continue   # its tables come from the player's dump
                stage = stages(d); seen = d / 'shader_seen.tsv'
                have = {k for k in stage if not seen.is_file()} or rp.keys(seen)
                for r in rows:
                    c = r.split('\t')
                    self.assertTrue(stage.get(c[1]) == 'vertex' and c[1] in have and (c[2] == '-' or stage.get(c[2]) == 'pixel' and c[2] in have), r)
        self.assertGreater(games, 250); self.assertGreater(total, 200000)

    def test_select(self):
        V, W, P, Q = ('%016x' % i for i in range(1, 5))
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / 'shader_map.tsv').write_text(''.join(f'a\t0\t{s}\t{k}\tx\n' for k, s in ((V, 'vertex'), (W, 'vertex'), (P, 'pixel'))), encoding='utf-8')
            (d / 'shader_pairs.tsv').write_text(f'{V}\t{P}\n', encoding='utf-8')
            theirs = [(V, P, 1, 0), (V, P, 4, 0), (W, P, 1, 0), (W, '-', 1, 0), (W, Q, 1, 0), (P, V, 1, 0)]
            self.assertEqual(rp.select(d, theirs, True), ([(V, P, 4, 0), (W, P, 1, 0), (W, '-', 1, 0)], 4, ''), 'no unknown shader, no swapped stage, no pair the step has')
            self.assertEqual(rp.select(d, theirs, True, cap=1)[0], [(V, P, 4, 0)])
            self.assertEqual(rp.select(d, theirs[4:] + theirs[:1], False), ([], 1, 'another build'))
            (d / 'shader_seen.tsv').write_text(f'{V}\tvertex\n{P}\tpixel\n', encoding='utf-8')
            self.assertEqual(rp.select(d, theirs, True)[0], [(V, P, 4, 0)], 'only shaders of the selected set')
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(rp.select(Path(t), [(V, P, 1, 0), (W, P, 4, 0)], True, cap=1)[0], [(V, P, 1, 0)], 'a profile without tables')
        self.assertEqual([rp.row(p) for p in ((V, P, 1, 0), (V, '-', 4, 0), (V, P, 1, 1))], [f'P\t{V}\t{P}', f'P\t{V}\t-\t4', f'P\t{V}\t{P}\t1\t1'])

    def test_no_key_reads_the_list(self):
        """No game is prepared again for a change of pso_manifest.tsv: over all profiles, neither the shader inputs digest nor the rewrite key opens it"""
        import dmsh_chain
        import game
        import pack_android
        opened = []; on = [True]
        sys.addaudithook(lambda e, a: opened.append(str(a[0])) if on[0] and e == 'open' else None)
        with tempfile.TemporaryDirectory() as t:
            mod = Path(t) / 'main'; mod.write_bytes(b'NSO0' + bytes(0x200)); n = 0
            for g in game.all_games():
                self.assertRegex(dmsh_chain.inputs(g), '^[0-9a-f]{12}$'); self.assertTrue(pack_android.rewrite_key(mod, g)); n += 1
        on[0] = False
        self.assertGreater(n, 400); self.assertTrue([p for p in opened if p.endswith('shader_map.tsv')], 'the hook sees the reads')
        self.assertFalse([p for p in opened if 'pso_manifest' in p])


if __name__ == '__main__': unittest.main()
