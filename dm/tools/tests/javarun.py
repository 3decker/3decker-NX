"""javac and java for the tests, the same on every OS.

The JVM tests compile the launcher's sources and run small Java mains. On a machine whose default charset is not UTF-8
(Windows' cp1252) javac misreads non-ASCII source text and java writes non-ASCII output in the local code page, which
the tests then fail to decode. Every test that runs javac or java goes through here:

- javac gets ``-encoding UTF-8`` (unless the call already names one);
- java gets ``-Dfile.encoding=UTF-8`` and the stdout/stderr encodings (JDK 17 uses ``file.encoding`` for a pipe, JDK
  19+ ``stdout.encoding``), so what it prints is UTF-8;
- text output is decoded as UTF-8 whatever the locale;
- every call has a timeout (``JAVARUN_TIMEOUT`` seconds, 600 by default), so a JVM test that never ends fails
  instead of hanging the suite.

Use ``javarun.run([...])`` / ``javarun.check_output([...])`` / ``javarun.Popen([...])`` where the test would call
the subprocess function of the same name. dm/tools/tests is on sys.path when unittest discovers it; peanuts/tests
appends it (``sys.path.append(str(REPO / 'dm/tools/tests'))``)."""

import os
import subprocess

TIMEOUT = float(os.environ.get('JAVARUN_TIMEOUT', '600'))
JAVAC_FLAGS = ('-encoding', 'UTF-8')
JAVA_FLAGS = ('-Dfile.encoding=UTF-8', '-Dstdout.encoding=UTF-8', '-Dstderr.encoding=UTF-8',
              '-Dsun.stdout.encoding=UTF-8', '-Dsun.stderr.encoding=UTF-8')


def _tool(argv0):
    name = os.path.basename(str(argv0)).lower()
    return name[:-4] if name.endswith('.exe') else name


def cmd(argv):
    """The command line with the encoding options added after the program name."""
    argv = list(argv)
    if not argv:
        return argv
    tool = _tool(argv[0])
    if tool == 'javac' and '-encoding' not in argv and not any(str(a) in ('-version', '--version') for a in argv):
        argv[1:1] = JAVAC_FLAGS
    elif tool == 'java':
        given = {str(a).split('=', 1)[0] for a in argv if str(a).startswith('-D')}
        argv[1:1] = [f for f in JAVA_FLAGS if f.split('=', 1)[0] not in given]
    return argv


def _text(kw):
    if (kw.get('text') or kw.get('universal_newlines')) and 'encoding' not in kw:
        kw['encoding'] = 'utf-8'
    return kw


def _kw(kw):
    kw.setdefault('timeout', TIMEOUT)
    return _text(kw)


def run(argv, **kw):
    return subprocess.run(cmd(argv), **_kw(kw))


def check_output(argv, **kw):
    return subprocess.check_output(cmd(argv), **_kw(kw))


def check_call(argv, **kw):
    return subprocess.check_call(cmd(argv), **_kw(kw))


def call(argv, **kw):
    return subprocess.call(cmd(argv), **_kw(kw))


def Popen(argv, **kw):
    """No timeout here: the caller owns the process (use communicate(timeout=...) or wait(timeout=...))."""
    return subprocess.Popen(cmd(argv), **_text(kw))
