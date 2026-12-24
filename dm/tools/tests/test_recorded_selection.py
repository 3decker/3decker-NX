"""A profile's selected set (shader_seen.tsv) holds every shader of the pipelines players recorded (pso_manifest.tsv), and only a profile whose map is far larger than what
play reaches has one: FINAL FANTASY VI prepared 114 of its 3,753 shaders, and a draw with any other was skipped. No game files needed."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LARGE = 50000   # shaders of a map: below it a phone prepares them all in some minutes


def stages(profile):
    with open(profile / 'shader_map.tsv', encoding='utf-8') as f:
        return {c[3]: c[2] for c in (l.split('\t', 4) for l in f) if len(c) > 3 and re.fullmatch(r'[0-9a-f]{16}', c[3])}


def recorded(profile):
    """The keys the R and C rows name, each with its stage (pso_skey: the vertex shader's name in the first 24 bytes, the pixel shader's in the next)"""
    out = {}
    p = profile / 'pso_manifest.tsv'
    for l in p.read_text(encoding='utf-8').splitlines() if p.is_file() else ():
        if l.startswith('C\t'): out[l.split('\t')[1][:16]] = 'compute'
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


if __name__ == '__main__': unittest.main()
