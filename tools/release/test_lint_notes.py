"""tools/release/lint_notes.py: what fails, what only warns, the summary limit, and the options. Runs with python -I."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint_notes as L  # noqa: E402


def rules(text, level=None):
    return [(f.level, f.rule) for f in L.lint_block('t', 1, text.splitlines()) if level is None or f.level == level]


class Fails(unittest.TestCase):
    def test_other_apps(self):
        for name in ('Peanuts', 'Peanuts Native', 'peanuts', 'Cherry Native', 'BananaNative', 'Banana Native', 'Asterwake', 'Polar', 'nxnative',
                     'seedds', 'Eden', 'yuzu', 'Suyu', 'Citron', 'Sudachi', 'Ryujinx', 'Lichii', 'Swap2', 'Anka', 'MaliPeanutGPT', 'AzaharPlus'):
            self.assertIn(('FAIL', 'otra app'), rules(f'- Arreglo de {name}.'), name)

    def test_word_match_only(self):
        self.assertEqual(rules('- Mods de GameBanana y la Pantalla de inicio (Edenia, Polaroid).', 'FAIL'), [])

    def test_switches(self):
        self.assertIn(('FAIL', 'switch interno'), rules('- Con DM_VK_ZOOM=1.'))
        self.assertIn(('FAIL', 'switch interno'), rules('- NX_SIGN_STORE y AW_PC_TREE.'))

    def test_hash(self):
        self.assertIn(('FAIL', 'hash'), rules('- Turnip c5ef4bd.'))
        self.assertIn(('FAIL', 'hash'), rules('- commit 0565cfed0a1b2c3d4e5f60718293a4b5c6d7e8f9.'))
        # all digits, or all letters, is not a hash
        self.assertEqual(rules('- códigos como 06861592 o la versión v1376256, deadbeef.', 'FAIL'), [])

    def test_files(self):
        for f in ('Updates.java', 'vka_fg_pace.h', 'loader.c', 'scan.py', 'patches.tsv', 'release.ps1'):
            self.assertIn(('FAIL', 'archivo'), rules(f'- Cambio en {f}.'), f)
        self.assertEqual(rules('- Con aes_keys.txt, Lossless.dll, un .nup o 0.5x, etc.', 'FAIL'), [])

    def test_code_span(self):
        self.assertIn(('FAIL', 'código'), rules('- Elige `save-backups`.'))

    def test_summary_line(self):
        self.assertEqual(rules('**Resumen:** ' + 'a' * 500, 'FAIL'), [])
        self.assertIn(('FAIL', 'resumen'), rules('**Resumen:** ' + 'a' * 501))
        self.assertIn(('FAIL', 'resumen'), rules('**In one line:** ' + 'a' * 501))

    def test_summary_block(self):
        ok = '<es-419>\n' + 'a' * 500 + '\n</es-419>'
        self.assertEqual(rules(ok, 'FAIL'), [])
        self.assertIn(('FAIL', 'resumen'), rules('<pt-BR>\n' + 'a' * 501 + '\n</pt-BR>'))


class Warns(unittest.TestCase):
    def test_jargon(self):
        for w in ('UBWC', 'R4G4', 'CASC', 'IPK', 'JIT', 'búfer', 'pase de dibujo', 'LZ4'):
            self.assertIn(('WARN', 'jerga'), rules(f'- Con {w} ahora.'), w)

    def test_origin_and_emulators(self):
        self.assertIn(('WARN', 'origen'), rules('- Arreglo tomado de otro lado.'))
        self.assertIn(('WARN', 'origen'), rules('- Perfil portado de otro lado.'))
        self.assertEqual(rules('- Portadas de GameTDB.'), [])
        self.assertIn(('WARN', 'emulador'), rules('- Abre Dolphin.'))
        self.assertIn(('WARN', 'emulador'), rules('- Abre Azahar.'))

    def test_tiers(self):
        for w in ('teléfonos viejos', 'GPU débiles', 'un teléfono muy potente', 'low-end phones', 'flagship', 'Snapdragon antiguos'):
            self.assertIn(('WARN', 'gama'), rules(f'- En {w}.'), w)
        self.assertEqual(rules('- En teléfonos de gama baja, media y alta.'), [])

    def test_neutral(self):
        self.assertIn(('WARN', 'neutral'), rules('- Lo que reportan los jugadores.'))
        self.assertIn(('WARN', 'neutral'), rules('- Le llega al desarrollador.'))
        self.assertEqual(rules('- Cualquier mando puede ser el jugador 1.'), [])

    def test_untested_once(self):
        self.assertEqual(rules('- A, sin probar.\n- B.'), [])
        self.assertIn(('WARN', 'sin probar'), rules('- A, sin probar.\n- B, sin probar.'))

    def test_warns_do_not_fail(self):
        self.assertEqual(rules('- Tomado de Dolphin para teléfonos viejos, con UBWC.', 'FAIL'), [])


SAMPLE = """# Changelog

## 1.0.1 (sin publicar)

**Resumen:** arreglos.

- Un arreglo de Peanuts.

## 1.0.0 (2026-01-01)

- Abre Dolphin.
"""


class Cli(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = L.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue() + err.getvalue()

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name, 'notes.md')
        self.file.write_text(SAMPLE, encoding='utf-8', newline='')

    def tearDown(self):
        self.dir.cleanup()

    def test_version(self):
        code, out = self.run_main(str(self.file), '--version', '1.0.1')
        self.assertEqual(code, 1)
        self.assertIn('FAIL notes.md 1.0.1:7: otra app «Peanuts»', out)
        code, out = self.run_main(str(self.file), '--version', '1.0.0')
        self.assertEqual(code, 0)
        self.assertIn('0 FAIL, 1 WARN', out)

    def test_all_and_warn_only(self):
        code, out = self.run_main(str(self.file), '--all')
        self.assertEqual(code, 1)
        self.assertIn('1 FAIL, 1 WARN', out)
        code, _ = self.run_main(str(self.file), '--all', '--warn-only')
        self.assertEqual(code, 0)

    def test_whole_file(self):
        code, out = self.run_main(str(self.file))
        self.assertEqual(code, 1)
        self.assertIn('FAIL notes.md:7:', out)

    def test_missing_version(self):
        code, out = self.run_main(str(self.file), '--version', '9.9.9')
        self.assertEqual(code, 2)
        self.assertIn('no "## 9.9.9" section', out)

    def test_needs_a_target(self):
        code, _ = self.run_main()
        self.assertEqual(code, 2)

    def test_changelog_passes(self):
        code, out = self.run_main('--all')
        self.assertEqual(code, 0, out)


if __name__ == '__main__':
    unittest.main()
