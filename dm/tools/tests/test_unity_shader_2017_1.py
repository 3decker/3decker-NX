"""unityfs.py's Shader layouts of Unity 2017.1 (type hash 5d6434c0…, Kingdom: New Lands) and 2020.3.1 (472bfa4c…, Nonogram Minimal), whose files carry no type trees.
A synthetic Shader is written field by field from each layout and read back through KNOWN_TREES, as the split's second pass reads a stripped file. No game files needed."""
import os, sys, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools')); sys.path.insert(0, str(Path(__file__).resolve().parent))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '01007BB017812000'   # shader_split loads a profile at import; other tests expect no default game
import unityfs
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had
from test_unity_shader_2021_3 import serialized_file, write

H2017_1 = bytes.fromhex('5d6434c04f879e08410f59355c6dfe0a')
H2020_3_1 = bytes.fromhex('472bfa4c1a5c40f3919aaa36ff509188')


def names(n): return [n.name] + [x for k in n.kids for x in names(k)]


def read_back(h, sub):
    p = {'progVertex': {'m_SubPrograms': [sub]}, 'm_HasInstancingVariant': True, 'm_Name': 'FORWARD'}
    o = {'m_ParsedForm': {'m_SubShaders': [{'m_Passes': [p], 'm_LOD': 200}], 'm_Name': 'Test/Shader'}, 'platforms': [19], 'compressedBlob': list(b'01234'),
         'm_Dependencies': [{'m_FileID': 0, 'm_PathID': 77}], 'm_ShaderIsBaked': True}
    tree = unityfs.known_tree(unityfs.CLASS_SHADER, h)
    body = bytearray(); write(tree, o, body)
    r = unityfs.Reader(bytes(body), True); unityfs._read(r, tree)
    (_, _, got), = unityfs.serialized_objects(serialized_file([bytes(body)], h=h), {}, {unityfs.CLASS_SHADER}, {(unityfs.CLASS_SHADER, h): tree})
    return r.p == len(body), got


class Layouts(unittest.TestCase):
    def test_2017_1(self):
        seen = names(unityfs.known_tree(unityfs.CLASS_SHADER, H2017_1))
        for f in ('zClip', 'm_MultiSampled', 'm_StructParams', 'm_ShaderRequirements', 'm_NonModifiableTextures'): self.assertNotIn(f, seen)
        whole, o = read_back(H2017_1, {'m_BlobIndex': 3, 'm_KeywordIndices': [1, 2, 3], 'm_GpuProgramType': 26})
        self.assertTrue(whole); self.assertTrue(o['m_ShaderIsBaked']); self.assertEqual(o['compressedBlob'], b'01234')
        p = o['m_ParsedForm']['m_SubShaders'][0]['m_Passes'][0]
        self.assertEqual((p['m_Name'], p['progVertex']['m_SubPrograms'][0]['m_BlobIndex']), ('FORWARD', 3))

    def test_2020_3_1(self):
        seen = names(unityfs.known_tree(unityfs.CLASS_SHADER, H2020_3_1))
        self.assertIn('m_LocalKeywordIndices', seen)
        for f in ('m_CommonParameters', 'm_IsPartialCB'): self.assertNotIn(f, seen)
        whole, o = read_back(H2020_3_1, {'m_BlobIndex': 4, 'm_GlobalKeywordIndices': [1], 'm_LocalKeywordIndices': [5, 6], 'm_GpuProgramType': 26})
        self.assertTrue(whole)
        self.assertEqual(o['m_ParsedForm']['m_SubShaders'][0]['m_Passes'][0]['progVertex']['m_SubPrograms'][0]['m_LocalKeywordIndices'], [5, 6])


if __name__ == '__main__':
    unittest.main()
