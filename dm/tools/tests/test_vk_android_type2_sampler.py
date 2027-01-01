"""PEANUTS(upstream-candidate): handle type 2 (Ryujinx's SeparateSamplerId) on Vulkan. vk_android_build.py type2_sampler finds the uniform word that holds the sampler ID itself
(the texture word in the driver table c2, the sampler ID in bank (high 16 bits of slots) - 1, word (handle >> 14) & 0x3fff), sampler_half binds it as SAMP_UBO and the caller marks it
DMSH_VK_BF_SAMP_RAW, which vka_bind.c samp_of takes as the ID itself instead of a handle's high 12 bits. No game files needed."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BUILD = REPO / 'dm/gfx/tools/vk_android_build.py'
HEADER = REPO / 'dm/gfx/nvn/dmsh_abi_vk.h'
BIND = REPO / 'dm/gfx/vk_android/vka_bind.c'


def functions():   # PEANUTS(upstream-candidate): type2_texture beside type2_sampler
    """type2_sampler and type2_texture, from the script's source (vk_android_build.py refuses to be imported)"""
    import sys
    sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
    import dmsh_abi
    src = BUILD.read_text(encoding='utf-8')
    a = src.index('def type2_sampler'); b = src.index('\n# PEANUTS(upstream-candidate) end', a)
    ns = {'re': re, 'abi': dmsh_abi}; exec(src[a:b], ns)
    return ns


def type2_sampler(): return functions()['type2_sampler']


class Type2Sampler(unittest.TestCase):
    def test_decode(self):
        f = type2_sampler()
        # The Witcher 3 (nxnative ca26ef65's example): slots 0xb0002 = texture in c2, sampler in c[10] = uniform slot 7
        self.assertEqual(f('fp_t_cb720898_2000005A'), (7, 0))
        self.assertEqual(f('fp_t_cb720898_20030020'), (7, 0xC * 4))
        self.assertEqual(f('fp_t_cb720898_2003C026'), (7, 0xF * 4))

    def test_other_handles_untouched(self):
        f = type2_sampler()
        self.assertIsNone(f('fp_t_cb65538_3041005C'))      # type 3: a constant sampler ID
        self.assertIsNone(f('fp_t2d_cb196615_10568000'))   # type 1: a separate sampler slot
        self.assertIsNone(f('fp_t_cb720899_2000005A'))     # texture not in c2
        self.assertIsNone(f('fp_t_cb131074_2000005A'))     # sampler bank 1: not a game uniform buffer
        self.assertIsNone(f('fp_i_cb720898_2000005A'))     # an image has no sampler

    def test_texture_half(self):   # PEANUTS(upstream-candidate)
        # Only the first word names the texture: the second is the sampler ID's word in c[10], whose byte offset 40 / 48 / 56 / 32 decode_tex took for
        # combined texture slots 1 / 2 / 3 / 0 of c2 (The Witcher 3 4.04d: 2,127 bindings in 1,148 shaders, among them its deferred light pass 7e064573d2f24090)
        t = functions()['type2_texture']
        self.assertEqual(t('fp_t_cb720898_2000005A'), 128)   # c2 word 0x5A = byte 0x168: separate texture 0
        self.assertEqual(t('fp_t_cb720898_2002807C'), 145)   # sampler word at byte 40 (would be combined slot 1)
        self.assertEqual(t('fp_t_cb720898_20030072'), 140)   # byte 48 (combined slot 2)
        self.assertEqual(t('fp_t_cb720898_20038076'), 142)   # byte 56 (combined slot 3)
        self.assertEqual(t('cp_t_cb524290_2002005C'), 129)   # byte 32 (combined slot 0), compute, sampler in c[7]
        self.assertEqual(t('fp_t_cb720898_2000000A'), 1)     # a combined texture word stays combined
        self.assertIsNone(t('fp_t_cb65538_3041005C'))
        self.assertIsNone(t('fp_t_cb720898_20000059'))       # a word between rows: no slot
        src = BUILD.read_text(encoding='utf-8')
        self.assertIn("if not img and type2_sampler(nm): e['reg'] = type2_texture(nm)", src)

    def test_flag(self):
        flags = {int(v): k for k, v in re.findall(r'#define DMSH_VK_(BF_\w+)\s+(\d+)', HEADER.read_text(encoding='utf-8'))}
        self.assertIn('BF_SAMP_RAW', flags.values())
        bit = next(b for b, k in flags.items() if k == 'BF_SAMP_RAW')
        self.assertEqual(bit & (bit - 1), 0, 'one bit')
        self.assertEqual(sum(1 for b in flags if b == bit), 1, 'no other BF_ flag shares it')
        self.assertLess(bit, 256, 'dmsh_vk_bind.flags is a uint8_t')
        src = BUILD.read_text(encoding='utf-8')
        self.assertIn("if type2_sampler(nm): e['flags'] |= VK['BF_SAMP_RAW']", src)
        self.assertIn('DMSH_VK_BF_SAMP_RAW', BIND.read_text(encoding='utf-8'))


class BothWordsInUniformBuffers(unittest.TestCase):
    """3DECKER-NX: shader_type2_ubo, after peanuts-native #1371: a type-2 handle whose texture word is in a game uniform buffer too (DOOM Eternal)"""
    def build(self, on):
        """ubo_type2_tex, sampler_half and classify from the script's source, for a profile with the key on or off"""
        import sys
        sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
        import dmsh_abi as abi, vk_android_spv as spv
        ns = functions(); src = BUILD.read_text(encoding='utf-8')
        db = (REPO / 'dm/gfx/tools/dmsh_build.py').read_text(encoding='utf-8')
        d = {'re': re, 'abi': abi, 'TEX_BASE': abi.C2_TEX, 'IMG_BASE': abi.C2_IMG, 'IMG_SLOTS': abi.C2_IMG_SLOTS, 'SEPTEX_BASE': abi.C2_SEPTEX, 'SEPTEX_SLOT0': abi.SEPTEX_SLOT0, 'SAMP_BASE': abi.C2_SAMP}
        exec(db[db.index('def decode_tex'):db.index('def c2_array')], d); d['c2_array'] = lambda nm, ty: None
        ns.update(spv=spv, NS=d, GAME={'shader_type2_ubo': 'on'} if on else {}, POOL_SUFFIX='_cb0_40000000', KIND_SAMP_DYN='samp_dyn', KIND_TEX_DYN='tex_dyn',
                  VK={k: int(v) for k, v in re.findall(r'#define DMSH_VK_(BF_\w+)\s+(\d+)', HEADER.read_text(encoding='utf-8'))})
        a = src.index('# 3DECKER-NX begin: a type-2 handle whose'); exec(src[a:src.index('\n\ndef storage_slots', a)], ns)
        return ns, abi, spv

    def record(self, name, on, desc=None):
        ns, abi, spv = self.build(on)
        r = {'name': name, 'desc': spv.VK_COMBINED if desc is None else getattr(spv, desc), 'count': 1, 'dim': None, 'id': 1, 'binding': 0}
        return ns['classify']('ps', r, {}, None), ns, abi

    def test_decode(self):
        f = self.build(True)[0]['ubo_type2_tex']
        self.assertEqual(f('fp_t_cb393221_2165C594'), ((2, 0x1650), (2, 0x165C)))
        self.assertEqual(f('fp_t2d_cb458757_20010004'), ((2, 0x10), (3, 0x10)))
        for other in ('fp_t_cb720898_2000005A', 'fp_t_cb131077_2165C594', 'fp_t2d_cb196615_10568000', 'fp_t_cb393221_3165C594', 'fp_i_cb393221_2165C594', 'fp_t_cb5_2A'):
            self.assertIsNone(f(other), other)

    def test_record(self):
        e, ns, abi = self.record('fp_t_cb393221_2165C594', True)
        self.assertEqual((e['kind'], e['reg'], e['off'], e['skind'], e['sreg'], e['soff'], e['flags']), (abi.KIND_TEX_UBO, 2, 0x1650, abi.KIND_SAMP_UBO, 2, 0x165C, ns['VK']['BF_SAMP_RAW']))
        e, ns, abi = self.record('fp_t_cb393221_2165C594', True, 'VK_SAMPLER')
        self.assertEqual((e['kind'], e['reg'], e['off'], e['flags']), (abi.KIND_SAMP_UBO, 2, 0x165C, ns['VK']['BF_SAMP_RAW']))

    def test_off_is_what_it_was(self):
        e, _, abi = self.record('fp_t_cb393221_2165C594', False)
        self.assertEqual((e['kind'], e['reg'], e['flags']), (abi.KIND_TEX, None, 0))   # no slot: the green movie and the black menus
        for n in ('fp_t_cb720898_2000005A', 'fp_t_cb7_2A', 'fp_t_cb65538_3041005C', 'fp_t2d_cb196615_10568000', 'fp_t_cb720898_2002807C'):
            self.assertEqual(self.record(n, True)[0], self.record(n, False)[0], n)   # the key changes no other handle

    def test_only_its_games(self):
        on = {p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if '\nshader_type2_ubo\ton' in p.read_text(encoding='utf-8')}
        self.assertEqual(on, {'0100B1A00D8CE000'})


if __name__ == '__main__':
    unittest.main()
