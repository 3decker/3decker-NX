"""The bundled Turnip's recipe (android/tools/thor-turnip/universal/build-universal.sh): which patches change whose shader cache, and the older chips driver.
NX_MESA_SRC (a Mesa clone that has c5ef4bd; needs bash, git, python3, mako and PyYAML) patches a copy of it in each mode and reads the GPU table back."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

UNIVERSAL = Path(__file__).resolve().parents[3] / 'android/tools/thor-turnip/universal'
PATCHES = UNIVERSAL / 'patches'
OLDER = ['a650-long-fs', 'a710-a720-a722', 'a7xx-gen1-base', 'a7xx-gen1-descriptors', 'a6xx-indirect-multi', 'a6xx-prede-sync']
MESA = 'c5ef4bdfabf2e1a76d5e41ab8e5d75ddbc121275'
BUILD_ID = '2110d8bb21fd7257c32de89b7eea98aaa0da8d35'   # the bundled driver's: another one makes every phone prepare its shaders again

DUMP = r'''
import contextlib, io, json, runpy, sys
tree, regs = sys.argv[1:3]
sys.path.insert(0, tree + '/src/freedreno/common')
sys.argv = ['x', '-p', regs]
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(tree + '/src/freedreno/common/freedreno_devices.py', run_name='x')
out = {}
for i, info in g['s'].gpus.items():
    if info.chip >= 6:
        out['%s %x' % (i.name, i.chip_id)] = dict(vars(info.props), **vars(info.quirks), chip=info.chip, tile=[info.tile_align_w, info.tile_align_h])
print(json.dumps(out))
'''


def read(p):
    return p.read_bytes().decode('utf-8')


def added(patch):
    return [l[1:].strip() for l in read(patch).split('\n') if l.startswith('+') and not l.startswith('+++')]


class Recipe(unittest.TestCase):
    sh = read(UNIVERSAL / 'build-universal.sh')

    def test_new_patches_of_the_bundled_driver_are_outside_the_build_id(self):
        loop = re.search(r'^for p in (.*query-waits.*); do\n(.*)\n', self.sh, re.M)
        self.assertEqual(loop.group(1).split()[-3:], ['a8xx/indexed-draw', 'indirect-draw-id', 'a7xx/ldc-k-sync'])
        self.assertNotIn('ids+=', loop.group(2))

    def test_compiler_flags_are_off_and_outside_the_build_id(self):
        names = ['ir3-brev', 'ir3-unroll2', 'ir3-unroll4']
        lines = [l for l in self.sh.split('\n') if '/ir3-' in l]
        self.assertEqual([re.search(r'/(ir3-\w+)\.patch', l).group(1) for l in lines], names)   # unroll4 changes what unroll2 adds
        for name, line in zip(names, lines):
            self.assertTrue(line.startswith('echo "patch '), line)   # not ap: the same build ID, so no phone prepares its shaders again
            flag = 'IR3_DBG_' + name[4:].upper()
            code = '\n'.join(added(UNIVERSAL.parent / (name + '.patch')))
            self.assertIn('if (ir3_shader_debug & %s)\nNIR_PASS(' % flag, code)   # the pass runs only when asked
            self.assertIn('{"%s",' % name[4:], code)
            self.assertNotIn('ir3_shader_debug_hash_key', read(UNIVERSAL.parent / (name + '.patch')))   # Mesa's own key counts every new flag

    def test_the_slower_shaders_are_a_choice_with_a_key_of_their_own(self):
        block = re.search(r'^if \[ -n "\$rebuild" \]; then\n(.*?)^fi$', self.sh, re.M | re.S).group(1)
        self.assertIn('fp32-mad-delay cache-key', block)
        self.assertIn('TU_SHADER_KEY', block)
        self.assertNotIn('fp32-mad-delay', self.sh.replace(block, ''))
        key = '\n'.join(added(PATCHES / 'shader-rebuild/cache-key.patch'))
        self.assertIn('fd_dev_gen(&device->dev_id) >= 8 ||', key)
        self.assertIn('QCTDD11168486_ep_ldc_k_sync', key)
        for f in ('ir3_delay.c', 'ir3_legalize.c'):   # the scheduler and the encoder must agree
            part = read(PATCHES / 'shader-rebuild/fp32-mad-delay.patch').split('diff --git a/src/freedreno/ir3/' + f)[1].split('diff --git')[0]
            self.assertIn('compiler->gen >= 8', part)

    def test_older_chips_is_another_driver(self):
        block = re.search(r'^if \[ -n "\$older" \]; then\n(.*?)^fi$', self.sh, re.M | re.S).group(1)
        self.assertEqual(re.search(r'for p in (.*?);', block).group(1).split(), OLDER)
        self.assertIn('ap "older-chips/$p"', block)   # in the build ID: caches of its own
        self.assertEqual({p.stem for p in (PATCHES / 'older-chips').iterdir()}, set(OLDER))
        a, b = (json.loads(read(UNIVERSAL / m)) for m in ('meta-universal.json', 'meta-older-chips.json'))
        self.assertEqual(a.keys(), b.keys())
        for k in ('name', 'driverVersion', 'description'):
            self.assertNotEqual(a[k], b[k])

    def test_every_new_patch_names_its_source(self):
        for p in [PATCHES / 'indirect-draw-id.patch', PATCHES / 'a7xx/ldc-k-sync.patch', *(PATCHES / 'older-chips').iterdir(), *(PATCHES / 'shader-rebuild').iterdir()]:
            head = read(p).split('diff --git')[0]
            for word in ('What: ', 'GPUs: ', 'From: ', 'Author: ', 'Licence: MIT'):
                self.assertIn(word, head, p.name)
            mr = re.search(r'merge_requests/(\d+)', head)
            if mr:
                self.assertIn('merge_requests/' + mr.group(1), read(UNIVERSAL / 'CREDITS.md'), p.name)


@unittest.skipUnless(os.environ.get('NX_MESA_SRC'), 'NX_MESA_SRC: a Mesa clone that has c5ef4bd')
class Source(unittest.TestCase):
    def patched(self, tmp, *options):
        """-> (the recipe's output, the patched tree's GPU table)"""
        src = Path(tmp) / ('mesa' + ''.join(options))
        git = ['git', '-c', 'advice.detachedHead=false']
        subprocess.run(git + ['clone', '-q', '--shared', '-n', os.environ['NX_MESA_SRC'], str(src)], check=True)
        subprocess.run(git + ['-C', str(src), 'checkout', '-q', MESA], check=True)
        out = subprocess.run(['bash', str(UNIVERSAL / 'build-universal.sh'), str(src), str(src) + '-work', *options, '--patch-only'], check=True, capture_output=True, text=True).stdout
        regs = src / 'src/freedreno/registers'
        names = subprocess.run([sys.executable, '-B', str(regs / 'gen_header.py'), '--rnn', str(regs), '--xml', str(regs / 'adreno/a6xx.xml'), 'py-defines'], check=True, capture_output=True, text=True).stdout
        (Path(tmp) / 'regs').mkdir(exist_ok=True)
        (Path(tmp) / 'regs/a6xx.py').write_text(names)
        gpus = json.loads(subprocess.run([sys.executable, '-B', '-c', DUMP, str(src), str(Path(tmp) / 'regs')], check=True, capture_output=True, text=True).stdout)
        return out, gpus

    def having(self, gpus, prop):
        return {re.sub(r'^(FD|Adreno ?(\(TM\) )?)', '', k.rsplit(' ', 1)[0]) for k, v in gpus.items() if v.get(prop)}

    def test_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, gpus = self.patched(tmp)
            self.assertIn('tu-build-id ' + BUILD_ID, out)
            self.assertNotIn('TU_SHADER_KEY', out)
            self.assertEqual(self.having(gpus, 'QCTDD11168486_ep_ldc_k_sync'), {'735', '740', '740v3', 'A32', 'X1-45', 'X1-85'})

            out, rebuilt = self.patched(tmp, '--shader-rebuild')
            self.assertIn('tu-build-id ' + BUILD_ID, out)
            self.assertIn('TU_SHADER_KEY', out)
            self.assertEqual(gpus, rebuilt)

            self.assertIn('fp32-mad-delay', self.patched(tmp, '--shader-rebuild', '--older-chips')[0])
            out, old = self.patched(tmp, '--older-chips')
            self.assertNotIn(BUILD_ID, out)
            gen1 = {'710', '720', '722', '725', '730'}
            for prop in ('QCTDD07824087_alias_fp_hp', 'non_fs_descriptor_prefetch_quirk', 'alias_tex_no_gpr_reuse_quirk'):
                self.assertEqual(self.having(old, prop), gen1, prop)
            a7xx = self.having({k: v for k, v in old.items() if v['chip'] >= 7}, 'chip')
            for prop in ('has_subpass_fence', 'has_fsr_attachment_tile_mode'):
                self.assertEqual(self.having(old, prop), a7xx - gen1, prop)
            self.assertEqual(self.having(old, 'has_bv'), a7xx - {'710', '720', '722'})
            self.assertEqual(self.having(old, 'fs_switch_label_instrlen'), {'650'})
            multi = self.having(old, 'indirect_multi_binning_quirk')
            self.assertLessEqual({'610', '618', '619', '630', '640', '680'}, multi)
            self.assertFalse({'620', '702', '704', '650', '660', '690'} & multi)
            prede = self.having(old, 'QCTDD04741152_prede_jp_sync')
            self.assertLessEqual({'618', '630', '640', '650', '702'}, prede)
            self.assertFalse(({'660', '690'} | a7xx) & prede)
            for k, v in old.items():
                self.assertEqual(v['tile'], [32, 16] if re.search(r'\b(FD)?7(10|20|22) ', k) else gpus[k]['tile'], k)


if __name__ == '__main__':
    unittest.main()
