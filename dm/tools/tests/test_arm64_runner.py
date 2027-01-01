"""dm/host/tests/arm64/run.py (make arm64) with a program that stops compiling: it says DOES NOT BUILD and ends with an error, and does not run the program of the build before.
A small tests folder built with this computer's own compiler; the arm64 tools are not needed."""
import importlib.util
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

RUN = Path(__file__).resolve().parents[2] / 'host/tests/arm64/run.py'
MAKE = '''../gen/$(GAME)/game_profile.h:
\tmkdir -p $(@D); touch $@
$(B)/t_%: t_%.c
\t$(CLANG) $< -o $@
run: $(B)/t_one $(B)/t_two
\t$(B)/t_one
\t$(B)/t_two
.PHONY: run
'''


@unittest.skipUnless(os.name == 'posix' and shutil.which('cc') and shutil.which('make'), 'no C compiler or make')
class Arm64Runner(unittest.TestCase):
    def run_tests(self, tests, *only):
        """What the runner prints and its exit status; the arm64 parts (tools, library, qemu's wrapper) are this computer's"""
        spec = importlib.util.spec_from_file_location('arm64_run', RUN)
        r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r)
        r.HERE = tests.parent / 'arm64'
        r.tools = lambda: dict(os.environ)
        r.library = lambda env, game: None

        def wrap():
            for p in r.OUT.glob('t_*'):
                if p.suffix != '.elf' and p.read_bytes()[:2] != b'#!':
                    p.rename(f'{p}.elf')
                    p.write_text('#!/bin/sh\nexec "$0.elf" "$@"\n')
                    p.chmod(0o755)
        r.wrap = wrap
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['run.py', '--game', 'g', '--tests', str(tests), *only]), redirect_stdout(out):
            with self.assertRaises(SystemExit) as end:
                r.main()
        return out.getvalue(), int(end.exception.code or 0)

    def test_a_program_that_stops_compiling(self):
        with tempfile.TemporaryDirectory() as t:
            tests = Path(t) / 'tests'
            tests.mkdir()
            (tests.parent / 'arm64').mkdir()
            cc = tests.parent / 'arm64/cc'
            cc.write_text('#!/bin/sh\nexec cc "$@"\n')
            cc.chmod(0o755)
            (tests / 'Makefile').write_text(MAKE)
            for n in ('t_one', 't_two'):
                (tests / f'{n}.c').write_text('int main(void) { return 0; }\n')
            out, code = self.run_tests(tests)
            self.assertIn('2 of 2 tests pass', out)
            self.assertEqual(code, 0)
            (tests / 't_one.c').write_text('int main(void) { return 0 }\n')
            for only in ((), ('t_one',)):
                out, code = self.run_tests(tests, *only)
                self.assertIn('DOES NOT BUILD  t_one', out)
                self.assertIn(f'{0 if only else 1} of {1 if only else 2} tests pass', out)
                self.assertEqual(code, 1)
            (tests / 't_one.c').write_text('int main(void) { return 0; }\n')
            self.assertEqual(self.run_tests(tests)[1], 0)


if __name__ == '__main__':
    unittest.main()
