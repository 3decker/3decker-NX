#!/usr/bin/env python3
"""The log lines of both engines that a report must not carry yet.

A report takes lines of the game's log (Feedback.java logExcerpt). Sending something new needs the project owner's yes, so every line that the engine did not write in
the version of report_lines_base.txt gets the kind "engine2" (Feedback.kind), which Feedback.logKinds does not name: it stays in the phone's log.

The Switch 1 engine and the app have a second list, report_lines_base_s1.txt: what they wrote in 2.1.4, whose new lines were looked at one by one. A line they write
since goes into NewLines.java as the Switch 2 engine's do, with the same kind.

A report of a game that could not be prepared takes lines of the build log and the end of the failed step's log (logExcerpt, stepEnd). The app's Java and the Python tools it
runs write those: report_lines_base_tools.txt has the texts that they had in 2.1.4, and a text since then goes into NewLines.TOOLS (kind "build"), wherever it is in a line.

  report_lines.py --write            NewLines.java again, after a line was added to an engine or taken out (test_report_lines.py says when)
  report_lines.py --list             the lines: file:line, how it is written, text
  report_lines.py --base REV         report_lines_base.txt again from a git revision: only when the owner agreed that everything up to REV may be sent
  report_lines.py --base1 REV        the same for report_lines_base_s1.txt: the lines of REV that nobody agreed to need a kind of their own in Feedback first
  report_lines.py --baset REV        the same for report_lines_base_tools.txt

Read from the source: the format of every log call, the pieces that are put into a line with snprintf, and the launcher's "[nxlaunch] " texts. Not seen: a new word in
the argument of an older line's %s, and a tool's text of under 16 letters."""
import argparse
import ast
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).with_name('report_lines_base.txt')
BASE1 = Path(__file__).with_name('report_lines_base_s1.txt')
BASET = Path(__file__).with_name('report_lines_base_tools.txt')
OUT = ROOT / 'android/app/src/main/java/dev/nxnative/android/NewLines.java'
TREES = ('s2/dm/host', 's2/dm/gfx', 's2/android/app/src/main', 's2/android/app/src/ondevice')
OLDER = ('dm/host', 'dm/gfx', 'dm/peanuts', 'android/app/src/main', 'android/app/src/ondevice')   # the Switch 1 engine and the app
SKIP = ('/tests/', '/tools/', '/ios/', '/mac/', '/third_party/', '/gen/', '/build/')
KINDS = ('.c', '.h', '.inc', '.cpp', '.java')

# What a log macro puts before the text it is given ("[dm] ", "[RED] ", "vk: ", "[vk] " and "[nvn] " are left out on both sides: Feedback's TAGS)
BEFORE = {'CLOG': 'DM_NVN_CAPTURE: ', 'CRED': 'DM_NVN_CAPTURE: ', 'SLOG': 'save sync: ', 'SLOGQ': 'save sync: ', 'SRED': 'save sync: ', 'GLOG': '[gl] '}
CALL = re.compile(r'\b([A-Z][A-Z0-9_]*(?:LOG|RED|ONCE)[A-Z0-9_]*|LOG|LOGQ|fprintf|snprintf|rss_log)\s*\(')
TAGS = re.compile(r'^(?:\[dm\] |\[RED\] |vk: |\[vk\] |\[nvn\] )+')
STR = r'"((?:[^"\\\n]|\\.)*)"'
FILE = re.compile(r'\.(?:tsv|bin|so|png|lib|txt)$')
CONV = re.compile(r'%(?:%|[-+ #0]*(?:\*|\d+)?(?:\.(?:\*|\d+))?(?:hh|h|ll|l|z|j|t|L)?[a-zA-Z])')

LOG_OUT = ('dm/host/fs_reads.h',)   # its unit test reads what it writes, so it takes the log as a parameter: fprintf(out, ...)

# Lines whose words changed and which tell what the base's line told, or less: they go as before
SAME = {
    # fs_reads.h's lines of before LOG_OUT, when this reader did not see them: they go or stay as they did (Feedback's kinds)
    'fs: the game file %.*s is damaged on this phone: its %llu bytes %s',
    'file read: x%d is in %.*s, %#llx bytes at +%#llx read into %#llx; the file: %s%s; its first bytes %#llx %#llx, in memory: %s',
    'file reads: the last %d game files read: %d damaged, %d not checked',
    '[nxlaunch] this start: mods ',   # not a line whose words changed: new in 2.1.6, with the owner's yes (2027-01-01) to send on or off and the number of cheats
    # new in 2.1.7, with the owner's yes (2027-01-01): what the game does with an amiibo, never which one or whose
    "amiibo: the game looked at the tag's UID",
    'amiibo: the game mounted the tag (target %d)',
    'amiibo: the game unmounted the tag',
    'amiibo: the game stopped looking with the tag on the stand (%s)',
    'NVN address lookup of an unknown name: %s: the game gets no function',
    'queue idle: tick %llu not reached in %.1f s (%d): not waited for',
    'GPU hang: %s; fence %llu not reached in %.1f s (done up to %llu, %llu handed to the queue, %llu reserved): nothing more is submitted, every fence reads as done',
    'GPU: fence %llu not reached after %.1f s (done up to %llu, %llu handed to the queue)',
    'submission commit on another thread than the first (fence %llu)',
    'storage buffer at %#llx spans separate physical ranges: it is not bound',
    'occlusion queries: DM_VK_OCCLUSION=0 not taken on Turnip with an Adreno 8xx (its GPU hangs without them; DM_VK_OCCLUSION_FORCE=1 to test): counted',
    'DLSS stand-in: rectangles past the textures (input %d,%d %dx%d of %dx%d, output %d,%d %dx%d of %dx%d): clamped',
    'FSR 3.1: the device lacks %s; the scene is scaled with GSR 2',
    'FSR 3.1: setup %d; the scene is scaled with GSR 2',
    "memory after the boot hold: anonymous %ld -> %ld MiB (the compiles' free heap given back in %.0f ms)",
    'a %ux%u D16 depth array of %u layers made without compression (Turnip, Adreno 740: sampled after depth writes; DM_VK_D16_ARRAY_UBWC=1 keeps it)',
    'glslc: saved a run-time compile output of %u bytes',
    'game asks to show an error: game version mismatch',
    'game asks to show an error: add-on content version mismatch',
}
SAME_HEADS = ('GPU hang: gate %llu (submission %llu) pending: ', 'sf: the game connects to service hid itself, ')
# 2.0.6's lines, which both engines write: Feedback has a kind of their own for each (passes, dispatches, shaders, waits, hid), so its word alone says whether they go
OWN_KINDS = ('a pass reopened on the same targets ', 'render passes split for a mesh draw, per frame, ', 'dispatches not run up to frame ', '; draws left out by a render condition ', '%s a shader with no key from ', 'missing shader ',
             '%#llx (in no module)', 'write that never ended: ', 'hid service: ', 'sf: hid ')
# the same for lines of the Switch 1 engine alone (sticks, parts)
OWN_KINDS1 = ('input: sticks', 'render conditions per frame: ', 'texture serial %llu %ux%u format %#x (%u levels) begins where serial ', 'pool slots at once: ', 'pool read of a null slot: ')

# What writes the build log and the steps' logs. The tools as the app packs them (android/app/build.gradle, tools.zip), less the ones that only a PC runs
TOOLS = re.compile(r'(?:s2/)?(?:scripts/[^/]+|dm/tools/(?!report_lines|docs_patches|env_switches)[^/]+|dm/games/(?:[^/]+/)?[^/]+|dm/gfx/tools/[^/]+|dm/peanuts/(?:[^/]+/)*[^/]+)\.py|(?:s2/)?android/app/src/(?:main|ondevice)/.+\.java')
TOOL_TREES = ('scripts', 'dm/tools', 'dm/games', 'dm/gfx/tools', 'dm/peanuts', 'android/app/src/main', 'android/app/src/ondevice')
TOLD, LONGEST = 16, 8   # letters of a tool's text, and of its longest piece between two values: it is looked for anywhere in a line, where a shorter one could be an older line's words
SINK = re.compile(r'\b(?:log|note|stepLog|line|fail|failed|accept|[A-Z]\w*(?:Exception|Error|Problem))\s*\(|\bLog\.[a-z]+\s*\(|BuildLog')
READERS = ('Feedback', 'GpuStop', 'NewLines', 'ExitNotice', 'LogDigest', 'WiiULog')   # what they say is what they look for in a log
SCREEN = re.compile(r'^import android\.(?:view|widget|app)\b', re.M)   # a file of a screen: only what its log calls and errors say, not its labels
# A tool's text that changed: what of it is new, for a line that says more only then
TOOL_SAME = {'%s record: code %s+%s or control %s+%s outside its %s bytes': '2NVN record: code %s+%s or control %s+%s outside its %s bytes'}


def call_texts(t, log=False):
    """log: the file writes the log through a parameter, out (LOG_OUT). (macro, line number, format) of each call that writes a text: its first string literals, joined as the compiler does (a PRI macro between them reads as %s)"""
    for m in CALL.finditer(t):
        ls = t.rfind('\n', 0, m.start()) + 1
        before = t[ls:m.start()]
        if '//' in before or before.lstrip().startswith(('*', '/*')): continue
        name = m.group(1)
        if name == 'fprintf' and not re.match(r'\s*stderr\s*,', t[m.end():m.end() + 40]) and not (log and re.match(r'\s*out\s*,', t[m.end():m.end() + 40])): continue
        a = re.compile(r'[^";{}]*?((?:' + STR + r'\s*(?:PRI\w+\s*)?)+)', re.S).match(t, m.end())
        if not a: continue
        text = re.sub(r'"\s*PRI\w+', 's"', a.group(1))
        yield name, t.count('\n', 0, m.start()) + 1, ''.join(re.findall(STR, text))


def norm(fmt):
    return TAGS.sub('', fmt.replace('\\n', '\n').strip('\n').replace('\n', ' ').replace('\\"', '"').replace('\\\\', '\\').replace('\\t', '\t'))


def texts(files):
    """{format: (where, how)} of the files [(name, text)]; how: line, piece (of a line that is put together) or java"""
    out = {}
    for name, t in files:
        t = t.replace('\r', '')
        if name.endswith('.java'):
            for m in re.finditer(r'"((?:\[RED\] )?\[nxlaunch\] (?:[^"\\\n]|\\.)*)"', t):
                line = t[t.rfind('\n', 0, m.start()) + 1:m.start()]
                if '//' not in line and not line.lstrip().startswith('*'): out.setdefault(norm(m.group(1)), (f'{name}:{t.count(chr(10), 0, m.start()) + 1}', 'java'))
            continue
        for macro, n, fmt in call_texts(t, name.endswith(LOG_OUT)):
            f = norm(BEFORE.get(macro, '') + TAGS.sub('', fmt))
            if macro == 'snprintf' and (' ' not in f or FILE.search(f)): continue   # a file's name
            if f: out.setdefault(f, (f'{name}:{n}', 'piece' if macro == 'snprintf' else 'line'))
    return out


def python_texts(t):
    """(line number, format) of each text in a Python file, its docstrings left out; a value in an f-string reads as %s"""
    tree = ast.parse(t); skip = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant): skip.add(id(n.value))
        if isinstance(n, ast.JoinedStr):
            skip.update(id(v) for v in n.values)
            yield n.lineno, ''.join(v.value.replace('%', '%%') if isinstance(v, ast.Constant) else '%s' for v in n.values)
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip: yield n.lineno, n.value


JAVA_TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|' + STR + r"|'(?:[^'\\\n]|\\.)+'|[;{}]", re.S)


def java_texts(t, screen=False):
    """(line number, format) of each text in a Java file (a screen's: only those of its log calls and errors), as its + puts it together; a value between two of them reads as %s"""
    parts = []; start = 0   # parts of a statement: (start, end, text)
    for m in JAVA_TOKEN.finditer(t):
        c = m.group(0)
        if c[0] == '"': parts.append((m.start(), m.end(), m.group(1))); continue
        if c not in (';', '{', '}'): continue
        if parts and not (screen and not SINK.search(t[start:m.end()])):
            line, text, end = None, '', 0
            for a, b, s in parts:
                gap = t[end:a].strip() if text else ''
                depth = [gap[:i].count('(') - gap[:i].count(')') for i in range(len(gap) + 1)]
                joined = text and gap[:1] == '+' and gap[-1:] == '+' and min(depth) == 0 == depth[-1] and not any(x in ',?:' and not d for x, d in zip(gap, depth))
                if joined: text += ('' if gap == '+' else '%s') + s.replace('%', '%%')
                else:
                    if text: yield line, text
                    line, text = t.count('\n', 0, a) + 1, s.replace('%', '%%')
                end = b
            yield line, text
        parts = []; start = m.end()


def tool_texts(files):
    """{format: (where, 'tool')} of the texts that the app's Java and the tools it runs may write in a build's logs"""
    out = {}
    for name, t in files:
        t = t.replace('\r', '')
        for n, f in java_texts(t, '/ui/' in name or bool(SCREEN.search(t))) if name.endswith('.java') else python_texts(t):
            if name.endswith('.java'):
                if re.search(r'\(\?|\\\\', f): continue   # a pattern
                f = f.replace('{}', '%s').replace('\\"', '"').replace('\\\\', '\\').replace('\\t', '\t').replace('\\n', '\n')
            for l in f.split('\n'):   # a log has them as lines of their own
                l = TAGS.sub('', l).strip()
                if ' ' in l and told(l) >= LONGEST and sum(len(s.strip()) for s in pieces(l)) >= TOLD and '[nxlaunch] ' not in l: l = TOOL_SAME.get(l, l); out.setdefault(l, (f'{name}:{n}', 'tool'))
    return out


def tool_files(rev=None):
    trees = [p + t for t in TOOL_TREES for p in ('', 's2/')]
    if rev: names = subprocess.run(['git', '-C', str(ROOT), 'ls-tree', '-r', '--name-only', rev, *trees], capture_output=True, check=True).stdout.decode('utf-8').split('\n')
    else: names = sorted(p.relative_to(ROOT).as_posix() for t in trees for k in ('*.py', '*.java') for p in (ROOT / t).rglob(k))
    names = [n for n in names if TOOLS.fullmatch(n) and '/tests/' not in n and not (n.endswith('.java') and Path(n).stem in READERS)]
    if not rev: yield from ((n, (ROOT / n).read_text(encoding='utf-8', errors='replace')) for n in names); return
    out = subprocess.run(['git', '-C', str(ROOT), 'cat-file', '--batch'], input=''.join(f'{rev}:{n}\n' for n in names).encode(), capture_output=True, check=True).stdout; at = 0
    for n in names:
        end = out.index(b'\n', at); size = int(out[at:end].split()[-1])
        yield n, out[end + 1:end + 1 + size].decode('utf-8', 'replace'); at = end + size + 2


def new_tool_texts():
    old = {l[i:i + 8] for l in BASET.read_text(encoding='ascii').splitlines()[1:] for i in range(0, len(l), 8)}
    return [(f, *w) for f, w in sorted(tool_texts(tool_files()).items()) if digest(f)[:8] not in old]


def wanted(n, trees): return n.endswith(KINDS) and n.startswith(tuple(t + '/' for t in trees)) and not any(s in n for s in SKIP)


def tree_files(trees=TREES):
    for t in trees:
        for p in sorted((ROOT / t).rglob('*')):
            n = p.relative_to(ROOT).as_posix()
            if wanted(n, trees) and p.is_file(): yield n, p.read_text(encoding='utf-8', errors='replace')


def rev_files(rev, trees):
    names = subprocess.run(['git', '-C', str(ROOT), 'ls-tree', '-r', '--name-only', rev, *trees], capture_output=True, check=True).stdout.decode('utf-8').split('\n')
    for n in names:
        if wanted(n, trees):
            yield n, subprocess.run(['git', '-C', str(ROOT), 'show', f'{rev}:{n}'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')


def digest(fmt): return hashlib.sha256(fmt.encode('utf-8')).hexdigest()[:10]


def base(path=BASE): return {h for l in path.read_text(encoding='ascii').splitlines() if not l.startswith('#') for h in l.split()}


def pieces(fmt): return [s.replace('%%', '%') for s in CONV.sub(lambda m: '%%' if m.group(0) == '%%' else '\0', fmt).split('\0')]


def told(fmt): return max((len(s.strip()) for s in pieces(fmt)), default=0)


def new_texts():
    """[(format, where, how)] of the engines' lines that their bases have not, without SAME and OWN_KINDS"""
    def of(trees, old, own):
        return {f: w for f, w in texts(tree_files(trees)).items() if digest(f) not in old and f not in SAME and not f.startswith(SAME_HEADS + OWN_KINDS + own) and told(f) >= (12 if w[1] == 'piece' else 4)}
    return [(f, *w) for f, w in sorted({**of(OLDER, base() | base(BASE1), OWN_KINDS1), **of(TREES, base(), ())}.items())]


def quote(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\t', '\\t') + '"'


def java(rows, tools):
    lines = sorted({f for f, _, how in rows if how != 'piece'}); parts = sorted({f for f, _, how in rows if how == 'piece'})
    b = ['package dev.nxnative.android;', '',
         '/**', ' * 3DECKER-NX: what the Switch 2 engine writes in the log since the version of dm/tools/report_lines_base.txt, and the Switch 1 engine and the app since that of report_lines_base_s1.txt: Feedback keeps these lines on the phone (kind "engine2").',
         ' * Made by dm/tools/report_lines.py --write, not by hand. The texts are formats as in C: %d, %s and the like stand for what the line says there', ' */',
         'final class NewLines {', '    private NewLines() {}', '', '    /** Whole lines, without their tags */', '    static final String[] LINES = {']
    b += [f'        {quote(f)},' for f in lines] + ['    };', '', '    /** Pieces that older lines have now: the line goes without them */', '    static final String[] PIECES = {']
    b += [f'        {quote(f)},' for f in parts]
    b += ['    };', '', "    /** What the app and its tools write in a build's logs since the version of report_lines_base_tools.txt, anywhere in a line (kind \"build\") */", '    static final String[] TOOLS = {']
    b += [f'        {quote(f)},' for f in sorted({f for f, *_ in tools})] + ['    };', '}', '']
    return '\n'.join(b)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--write', action='store_true'); a.add_argument('--list', action='store_true'); a.add_argument('--base', metavar='REV'); a.add_argument('--base1', metavar='REV'); a.add_argument('--baset', metavar='REV')
    a = a.parse_args()
    for rev, path, trees, who in (a.base, BASE, TREES + OLDER, 'both engines'), (a.base1, BASE1, OLDER, 'the Switch 1 engine and the app'):
        if not rev: continue
        sha = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short=9', rev], capture_output=True, check=True, text=True).stdout.strip()
        h = sorted({digest(f) for f in texts(rev_files(rev, trees))})
        path.write_text(f'# What a report may carry: the log lines {who} wrote at {sha} (digests of their formats; report_lines.py --base{"1" * (path == BASE1)})\n'
                        + ''.join(' '.join(h[i:i + 14]) + '\n' for i in range(0, len(h), 14)), encoding='ascii', newline='')
    if a.baset:
        sha = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short=9', a.baset], capture_output=True, check=True, text=True).stdout.strip()
        h = ''.join(sorted({digest(f)[:8] for f in tool_texts(tool_files(a.baset))}))
        BASET.write_text(f"# What a report may carry of a build's logs: the texts of the app's Java and of its tools at {sha} (digests of 8, one after another; report_lines.py --baset)\n"
                         + ''.join(h[i:i + 160] + '\n' for i in range(0, len(h), 160)), encoding='ascii', newline='')
    rows = new_texts(); tools = new_tool_texts()
    if a.write: OUT.write_text(java(rows, tools), encoding='utf-8', newline='')
    if a.list: sys.stdout.reconfigure(encoding='utf-8'); [print(f'{w}\t{how}\t{f}') for f, w, how in rows + tools]
    print(f'{len(rows)} texts of the engines and {len(tools)} of a build stay on the phone', file=sys.stderr)


if __name__ == '__main__': main()
