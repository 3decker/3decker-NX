"""cc for the tests that build a piece of the host for this computer, the same on every OS.

The host's code is POSIX C. A Windows C library lacks a few of its calls (setenv, pread, gettid, sys/mman.h ...), so on Windows
``hostcc.run([...])`` adds the folder hostcc_win: posix_small.h, included before the test's own source, and stand-ins for the missing
headers. On Linux _GNU_SOURCE is defined, as Android's C library declares those calls without it. Elsewhere the command is run as given. Text output is decoded as UTF-8 and every call has a timeout, as in javarun.py.

What cannot be given on Windows is skipped with ``posix_only``: signals and alarm(), fork, extended attributes, Android's Binder.

s2/dm/tools/tests holds the same file and folder (test_shared_helpers.py keeps them equal)."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

WINDOWS = os.name == 'nt'
SHIM = Path(__file__).resolve().parent / 'hostcc_win'
FLAGS = ['-I', str(SHIM), '-include', str(SHIM / 'posix_small.h')] if WINDOWS else ['-D_GNU_SOURCE='] if sys.platform.startswith('linux') else []
TIMEOUT = float(os.environ.get('HOSTCC_TIMEOUT', '300'))


def run(argv, **kw):
    """subprocess.run of a compiler's command line (['cc', ...] or ['clang', ...])"""
    kw.setdefault('timeout', TIMEOUT)
    if (kw.get('text') or kw.get('universal_newlines')) and 'encoding' not in kw: kw['encoding'] = 'utf-8'
    thread = ['-pthread'] if WINDOWS and '-pthread' not in argv and '-lpthread' not in argv and '-c' not in argv and '-fsyntax-only' not in argv else []   # its own library there
    return subprocess.run([argv[0], *FLAGS, *argv[1:], *thread], **kw)


def is_clang(cc='cc'):
    try: return 'clang' in subprocess.run([cc, '--version'], capture_output=True, encoding='utf-8', errors='replace', timeout=60).stdout
    except OSError: return False


def posix_only(what):
    """Skips a test or a class on Windows; what: the calls it needs that Windows has nothing like"""
    return unittest.skipIf(WINDOWS, f'not on Windows: {what}')
