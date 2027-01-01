#!/usr/bin/env python3
# 3decker-NX "prepare on the PC": the steps prep.ps1 asks of Python. Every tool that makes the pack is the installed APK's own (its tools.zip); this file only reads
# the APK, unpacks its tools, sets them up for Windows, finds the game's title and checks the finished pack against what that APK asks of a pack.
#   apk <apk> <root>                         the APK's facts (BuildConfig of both sides, from its classes*.dex) and both tool sets unpacked into <root>/tools/<sha16>
#   setup <tools> <libdmsh_xlate.so> <extras> [<translators>]   the PC setup of one tool set: missing Ryujinx build files, the dmsh_xlate program (dotnet build, or the one of
#                                            <translators>/<tree digest>, built before from the same sources: tools/pc-app), the tool_lock.py exception (AW_PC_TREE) for
#                                            that program; prints the translator tree digest of the APK's library
#   title <game> <s1 tools> <s2 tools>       the game's title ID, the side (s1: 3decker-NX's engine, s2: Asterwake) and program that run it
#   verify <pack> <apk facts json> <side>    the finished pack against the APK's pack rules (pack.tsv, keys, shader library version and inputs)
# Output: one JSON object on the last line of stdout (other lines are progress). Exit 1 with a [RED] line on an error.
import hashlib, json, os, re, shutil, struct, subprocess, sys, zipfile
from pathlib import Path
import packed_table

HERE = Path(__file__).resolve().parent
SIDES = {'s1': ('assets/pack/', 'libdmsh_xlate.so', 'dev/nxnative/android/BuildConfig'),
         's2': ('assets/s2/pack/', 'libdmsh_xlate_s2.so', 'dev/nxnative/android/s2/BuildConfig')}


class Fail(Exception): pass


def out(obj): print(json.dumps(obj), flush=True)


# ---- dex: the static String / boolean values of a class (BuildConfig), and the string pool ----
def uleb(b, o):
    r = s = 0
    while True:
        x = b[o]; o += 1; r |= (x & 0x7f) << s; s += 7
        if x < 0x80: return r, o


class Dex:
    def __init__(self, b):
        self.b = b
        (self.ns, self.so, self.nt, self.to, _, _, self.nf, self.fo, _, _, self.nc, self.co) = struct.unpack_from('<12I', b, 0x38)

    def string(self, i):
        o = struct.unpack_from('<I', self.b, self.so + 4 * i)[0]
        _, o = uleb(self.b, o)
        e = self.b.index(b'\0', o)
        return self.b[o:e].decode('utf-8', 'replace')   # MUTF-8: the BuildConfig strings are ASCII

    def strings(self):
        for i in range(self.ns): yield self.string(i)

    def type_name(self, i): return self.string(struct.unpack_from('<I', self.b, self.to + 4 * i)[0])

    def field(self, i):
        _, _, name = struct.unpack_from('<HHI', self.b, self.fo + 8 * i)
        return self.string(name)

    def field_type(self, i):
        _, t, _ = struct.unpack_from('<HHI', self.b, self.fo + 8 * i)
        return self.type_name(t)

    def value(self, o):
        """(value, next offset) of an encoded_value"""
        h = self.b[o]; o += 1; t, arg = h & 0x1f, h >> 5
        if t == 0x1e: return None, o
        if t == 0x1f: return bool(arg), o
        if t == 0x1c:
            n, o = uleb(self.b, o); vals = []
            for _ in range(n): v, o = self.value(o); vals.append(v)
            return vals, o
        if t == 0x1d:
            _, o = uleb(self.b, o); n, o = uleb(self.b, o)
            for _ in range(n): _, o = uleb(self.b, o); _, o = self.value(o)
            return None, o
        raw = int.from_bytes(self.b[o:o + arg + 1], 'little'); o += arg + 1
        if t == 0x17: return self.string(raw), o
        return raw, o

    def statics(self, cls, typed=False):
        """{field name: value} of a class's static fields that have a constant value (a field set in <clinit> reads None); typed: {name: (descriptor, value)}"""
        want = 'L' + cls + ';'
        for k in range(self.nc):
            ci, _, _, _, _, _, data, sv = struct.unpack_from('<8I', self.b, self.co + 32 * k)
            if self.type_name(ci) != want: continue
            if not data: return {}
            nsf, o = uleb(self.b, data)
            _, o = uleb(self.b, o); _, o = uleb(self.b, o); _, o = uleb(self.b, o)
            fields, idx = [], 0
            for _ in range(nsf):
                d, o = uleb(self.b, o); _, o = uleb(self.b, o); idx += d; fields.append((self.field(idx), self.field_type(idx)))
            vals = []
            if sv:
                n, o = uleb(self.b, sv)
                for _ in range(n): v, o = self.value(o); vals.append(v)
            if typed: return {f: (t, vals[i] if i < len(vals) else None) for i, (f, t) in enumerate(fields)}
            return {f: (vals[i] if i < len(vals) else None) for i, (f, _) in enumerate(fields)}
        return None


def apk_dexes(z):
    return [Dex(z.read(n)) for n in sorted(z.namelist()) if re.fullmatch(r'classes\d*\.dex', n)]


def sha256_entry(z, name):
    h = hashlib.sha256()
    with z.open(name) as f:
        while b := f.read(8 << 20): h.update(b)
    return h.hexdigest()


def cmd_apk(apk, root):
    """The APK's facts and its two tool sets in the cache (each unpacked once, by its tools.zip's SHA-256)"""
    root = Path(root)
    facts = {'apk': str(Path(apk).resolve()), 'sides': {}}
    with zipfile.ZipFile(apk) as z:
        names = set(z.namelist())
        dexes = apk_dexes(z)
        profile_rows = {}
        for d in dexes:   # 3decker-NX's NX_PROFILES is joined in <clinit> from one string constant per profile: "<title ID>\t<name>\t<shaders>\t<inputs>\t<builds>..."
            for s in d.strings():
                if re.match(r'[0-9A-F]{16}\t', s) and '\n' not in s: profile_rows.setdefault(s[:16], s)   # (the Switch 2 side's list is one string: below)
        for side, (assets, lib, cls) in SIDES.items():
            if assets + 'tools.zip' not in names: continue
            bc = None
            for d in dexes:
                bc = d.statics(cls)
                if bc is not None: break
            if not bc: raise Fail(f'{apk}: no {cls} in its classes: not a 3decker-NX APK')
            sha = sha256_entry(z, assets + 'tools.zip'); key = sha[:16]
            tools = root / 'tools' / key
            if not (tools / '.unpacked').is_file():
                print(f'unpacking the {side} tools ({key}) ...', flush=True)
                tmp = root / 'tools' / (key + '.partial'); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
                zf = tmp / 'tools.zip'
                with z.open(assets + 'tools.zip') as src, open(zf, 'wb') as dst: shutil.copyfileobj(src, dst, 8 << 20)
                with zipfile.ZipFile(zf) as t:
                    for n in t.namelist():   # never outside the folder
                        if n.startswith('/') or '..' in n.split('/') or '\\' in n: raise Fail(f'tools.zip entry {n!r} points outside its folder')
                    t.extractall(tmp)
                zf.unlink()
                try: packed_table.unpack_tree(tmp)   # the shader maps (from 1.7.3) and pairs tables (from 2.1.5) an APK has packed, made plain as the phone does
                except packed_table.Damaged as e: raise Fail(str(e))
                (tmp / '.unpacked').write_text(sha + '\n')
                shutil.rmtree(tools, ignore_errors=True); tmp.rename(tools)
            libdir = tools / 'apk-lib'; libdir.mkdir(exist_ok=True)
            with z.open('lib/arm64-v8a/' + lib) as src, open(libdir / lib, 'wb') as dst: shutil.copyfileobj(src, dst, 8 << 20)
            ver = z.read(assets + 'version.txt').decode().strip() if assets + 'version.txt' in names else ''
            header = (tools / 'dm/gfx/nvn/dmsh_chain_vk.h').read_text(encoding='utf-8', errors='replace')
            m = re.search(r'#define DMSH_VK_CHAIN "([0-9a-f]+)"', header)
            row = {k: bc.get(k) for k in ('VERSION_NAME', 'APPLICATION_ID', 'NX_COMMIT', 'NX_DIRTY', 'NX_DMSH_VK_CHAIN', 'NX_DMSH_VK_ABI', 'NX_DMSH_VK_ABI_COMPAT', 'NX_REWRITER',
                                           'NX_XLATE_SOURCE', 'NX_KITS', 'NX_PACK_ENGINE', 'NX_GENERIC_HOST')}
            facts['sides'][side] = dict(row, tools=str(tools), tools_sha=sha, lib=str(libdir / lib), version_txt=ver, tools_chain=m.group(1) if m else None)
            if row['NX_DMSH_VK_CHAIN'] and m and m.group(1) != row['NX_DMSH_VK_CHAIN']:
                raise Fail(f'{side}: the APK loads shader libraries of version {row["NX_DMSH_VK_CHAIN"]}, its tools make {m.group(1)}: a broken APK')
        s1 = facts['sides'].get('s1', {})
        facts['version'] = s1.get('VERSION_NAME'); facts['app_id'] = s1.get('APPLICATION_ID')
        facts['profiles_s1'] = profile_rows
        if 's2' in facts['sides']:   # the Switch 2 side's own list (a string constant there)
            facts['profiles_s2'] = {}
            for d in dexes:
                v = d.statics(SIDES['s2'][2])
                if v and v.get('NX_PROFILES'):
                    for r in v['NX_PROFILES'].split('\n'): facts['profiles_s2'][r[:16]] = r
    (root / 'apk-facts.json').write_text(json.dumps(facts, indent=1))
    out({k: v for k, v in facts.items() if not k.startswith('profiles')})


# ---- setup of one tool set ----
TOOL_LOCK_OLD = "def sha16(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]\n"
TOOL_LOCK_NEW = (HERE / 'tool_lock_pc.py.txt')


def run(cmd, **k):
    r = subprocess.run(cmd, capture_output=True, text=True, errors='replace', **k)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def cmd_setup(tools, lib, extras, translators=None):
    tools, extras = Path(tools), Path(extras)
    gfx = tools / 'dm/gfx/tools'
    # 1. Ryujinx build files tools.zip leaves out (not translator sources: not in the tree digest)
    ry = tools / 'dm/third_party/ryujinx'
    for f in extras.rglob('*'):
        if f.is_file():
            t = ry / f.relative_to(extras)
            if not t.exists(): t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, t); print(f'added {t.relative_to(tools)}', flush=True)
    # 2. the translator library of the APK is built from this very tree (its embedded digest): the tree digest the exception is keyed by
    code, said = run([sys.executable, str(gfx / 'xlate_tree.py'), '--check-lib', lib])
    if code: raise Fail('the APK\'s translator library is not built from its own tools: ' + said.strip())
    m = re.search(r'tree ([0-9a-f]{16})', said)
    if not m: raise Fail('xlate_tree.py printed no tree digest: ' + said.strip())
    tree = m.group(1)
    # 3. the tool_lock.py exception: the dlls built here (another compiler, other bytes) count as the lock's when this tree's digest is AW_PC_TREE. tool_lock.py is not
    #    a chain file (dmsh_chain.py, DMSH_VK_CHAIN): the library's version and every shader's key are unchanged
    tl = gfx / 'tool_lock.py'; src = tl.read_text(encoding='utf-8')
    if 'AW_PC_TREE' not in src:
        if src.count(TOOL_LOCK_OLD) != 1: raise Fail(f'{tl}: its sha16 is not the one this tool patches; this tool needs an update for this app version')
        tl.write_text(src.replace(TOOL_LOCK_OLD, TOOL_LOCK_NEW.read_text(encoding='utf-8')), encoding='utf-8', newline='\n')
        print('tool_lock.py: PC exception added', flush=True)
    # 4. the translator program, built from the same sources (dotnet build, the .NET 10 SDK)
    bin_ = gfx / 'dmsh_xlate_bin'
    exe = bin_ / 'dmsh_xlate.exe'
    if translators and not (exe.is_file() and (bin_ / 'dmsh_xlate.dll').is_file()):
        made = Path(translators) / tree
        if not (made / 'dmsh_xlate.exe').is_file(): raise Fail(f'no translator for this app version here (tree {tree}): get the PC program of the same version as the app')
        part = bin_.with_name(bin_.name + '.partial'); shutil.rmtree(part, ignore_errors=True); shutil.copytree(made, part)
        shutil.rmtree(bin_, ignore_errors=True); part.rename(bin_)
    if not (exe.is_file() and (bin_ / 'dmsh_xlate.dll').is_file()):
        print('building the translator (dotnet build, a few minutes the first time) ...', flush=True)
        code, said = run(['dotnet', 'build', str(gfx / 'dmsh_xlate/dmsh_xlate.csproj'), '-c', 'Release', '-o', str(bin_), '-nologo', '-v', 'q'],
                         env=dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1'))
        if code or not exe.is_file(): raise Fail('dotnet build of the translator failed:\n' + '\n'.join(said.strip().splitlines()[-15:]))
    # 5. the same check vk_android_build.py makes before it translates anything (check_translator: the dlls against the lock, the embedded source digest)
    probe = ("import os, sys; sys.path.insert(0, sys.argv[1]); import dmsh_chain, tool_lock\n"
             "lock = dict(l.rstrip('\\n').split('\\t', 1) for l in open(dmsh_chain.LOCK) if '\\t' in l and not l.startswith('#'))\n"
             "bad = [d for d in ('dmsh_xlate.dll', 'Ryujinx.Graphics.Shader.dll', 'Ryujinx.Common.dll') if tool_lock.sha16(os.path.join(dmsh_chain.XLATE_DIR, d)) != lock.get(d)]\n"
             "emb = tool_lock.xlate_embedded()\n"
             "if emb != lock.get('xlate_source') or emb != dmsh_chain.xlate_source_sha(): bad.append('source ' + emb + ' / lock ' + str(lock.get('xlate_source')))\n"
             "print('BAD ' + '; '.join(bad) if bad else 'OK ' + emb)\n")
    code, said = run([sys.executable, '-c', probe, str(gfx)], env=dict(os.environ, AW_PC_TREE=tree, XLATE=str(exe)))
    if 'OK ' not in said: raise Fail('the translator built here does not pass the tools\' own check: ' + said.strip())
    out({'tree': tree, 'xlate': str(exe), 'xlate_source': said.split('OK ', 1)[1].strip()})


# ---- the game's title ----
def aci_program_id(npdm):
    if npdm[:4] != b'META': raise Fail('main.npdm is not an NPDM')
    off = struct.unpack_from('<I', npdm, 0x70)[0]
    if npdm[off:off + 4] != b'ACI0': raise Fail('main.npdm has no ACI0 section')
    return '%016X' % struct.unpack_from('<Q', npdm, off + 0x10)[0]


def newest_version_dir(game):
    ups = [d for d in (game / 'updates').glob('*') if d.is_dir() and d.name.isdigit()] if (game / 'updates').is_dir() else []
    return max(ups, key=lambda d: int(d.name)) if ups else None


def cmd_title(game, s1, s2):
    game = Path(game)
    have = {side: Path(t) for side, t in (('s1', s1), ('s2', s2)) if t and Path(t).is_dir()}
    def profile(tid):
        for side, t in have.items():
            if (t / 'dm/games' / tid / 'game.tsv').is_file(): return side
        return None
    members, name = [], ''
    if game.is_file():
        if game.suffix.lower() == '.xci': raise Fail(f'{game.name}: an XCI cannot be read here (it needs the console\'s keys). Use a .nup or a dump folder of the game.')
        sys.path.insert(0, str(Path(s1 or s2) / 'dm/tools'))
        import nup
        try: n = nup.open_nup(str(game))
        except nup.Error as e:
            msg = str(e)
            if 'plaintext' in msg or 'ticket' in msg: raise Fail(f'{game.name} is a retail (encrypted) NSP: the PC tools read only .nup files, plaintext NSPs and dump folders. '
                                                               'Make a .nup of the game first (for example with the app on the phone), or use a dump folder.')
            raise Fail(f'{game.name} cannot be read: {msg}')
        p = n.default()
        tid = aci_program_id(n.read(n.find('exefs/main.npdm', ('pkg', p.index))))
        for k in n.programs():
            q = max((x for x in n.packages if x.program == k and x.kind in (nup.BASE, nup.UPDATE)), key=lambda x: x.version, default=None)
            if q: members.append(('%016X' % ((q.title_id & ~0xFFF) + k), k))
    else:
        cands = [game / 'base/exefs/main.npdm', game / 'exefs/main.npdm']
        nv = newest_version_dir(game)
        if nv: cands.append(nv / 'exefs/main.npdm')
        f = next((c for c in cands if c.is_file()), None)
        if f is None: raise Fail(f'{game} has no main.npdm (base/exefs/, updates/<version>/exefs/ or exefs/): not a dump folder')
        tid = aci_program_id(f.read_bytes())
        for d in sorted(game.glob('updates/*/program/*')) + sorted(game.glob('base/program/*')) + sorted(game.glob('program/*')):
            npd = d / 'exefs/main.npdm'
            if d.name.isdigit() and npd.is_file(): members.append((aci_program_id(npd.read_bytes()), int(d.name)))
    side, program = profile(tid), 0
    if side is None:
        for mid, k in members:
            if profile(mid): side, tid, program = profile(mid), mid, k; break
    out({'title': tid, 'side': side, 'program': program, 'members': [m for m, _ in members]})


def runtime_shaders(d, rows):
    """Whether the game compiles shaders with its own compiler while it runs, which only a phone can save (game.tsv glslc_outputs; rows of shader_map.tsv whose source is a
    /glslc_capture/ file, less those shader_optional.tsv lets a dump lack): no split finds them, so a PC cannot build the profile's library"""
    if any(k.startswith('guest_') for k in rows): return False   # no NVN library to build
    if 'glslc_outputs' in rows: return True
    table = lambda n: [l.split('\t') for l in (d / n).read_text(encoding='utf-8', errors='replace').splitlines() if l and not l.startswith('#')] if (d / n).is_file() else []
    keys = {c[3] for c in table('shader_map.tsv') if len(c) > 4 and c[0].endswith('.bin') and c[4].startswith('/glslc_capture/')}
    return bool(keys - {c[0] for c in table('shader_optional.tsv')})


def cmd_profile(tools, tid):
    """What the PC needs to know of a profile before it starts: its name, its shader set (a selected set: shader_seen.tsv) and whether its shaders sit in Unreal paks"""
    d = Path(tools) / 'dm/games' / tid
    rows = {}
    for l in (d / 'game.tsv').read_text(encoding='utf-8', errors='replace').splitlines():
        if l and not l.startswith('#') and '\t' in l: rows.setdefault(l.split('\t', 1)[0], l.split('\t', 1)[1])
    text = (d / 'game.tsv').read_text(encoding='utf-8', errors='replace').lower()
    unreal = any(x in (rows.get('romfs_marker', '') + rows.get('zip_store', '')).lower() for x in ('.ucas', '.utoc', '.pak'))
    out({'name': rows.get('name', tid), 'unreal': unreal, 'oodle_note': 'oodle' in text, 'selected_set': (d / 'shader_seen.tsv').is_file(),
         'guest_vulkan': 'guest_vulkan' in rows or 'guest_spirv' in rows, 'has_shader_map': (d / 'shader_map.tsv').is_file(), 'runtime_shaders': runtime_shaders(d, rows),
         # its shader tables come from the player's dump (ShaderLibs.adoptSplitTables, on the phone only)
         'tables_from_dump': not (d / 'shader_map.tsv').is_file() and 'no nvn shaders' not in text and not any(k.startswith('guest_') for k in rows)})


# ---- the finished pack against the APK's rules (Pack.java, PackCheck.java, Pack.libraryProblem) ----
def cmd_verify(pack, facts_file, side):
    pack = Path(pack); facts = json.loads(Path(facts_file).read_text())
    sf = facts['sides'][side]
    ok, bad = [], []
    def check(cond, good, why): (ok if cond else bad).append(good if cond else why)
    rows = {}
    for l in (pack / 'pack.tsv').read_text(encoding='utf-8').splitlines():
        if '\t' in l: rows.setdefault(l.split('\t', 1)[0], []).append(l.split('\t', 1)[1])
    one = lambda k: rows.get(k, [''])[0]
    check(one('format') == '1', 'pack.tsv format 1', f'pack.tsv format {one("format")!r}, the app reads 1')
    check(one('target') == 'android', 'target android', f'target {one("target")!r}')
    tid = one('title_id').upper()
    mods = one('modules').split()
    for m in mods:
        check((pack / f'{m}.patched.bin').is_file(), f'{m}.patched.bin', f'no {m}.patched.bin')
        kf = pack / f'{m}.android.key'
        check(kf.is_file(), f'{m}.android.key (code finished)', f'no {m}.android.key: the code is unfinished')
        keys = dict(r.split('\t', 1) for r in rows.get('rewrite_key', []) if '\t' in r)
        if kf.is_file() and m in keys: check(keys[m].strip() == kf.read_text().strip(), f'{m} rewrite_key row = key file', f'{m}: rewrite_key row differs from its key file')   # (optional rows: these tools may write none)
    chain = sf['NX_DMSH_VK_CHAIN']
    lib = pack / 'shaders' / f'v-{chain}' / 'dmsh_vk.lib'
    guest = False
    prof_row = (facts.get('profiles_s1') if side == 's1' else facts.get('profiles_s2') or {}).get(tid)
    if prof_row:
        c = prof_row.split('\t')
        guest = len(c) > 3 and (c[3].startswith('spirv:') or c[3].startswith('vulkan:'))
    if guest: ok.append('guest Vulkan game: no shader library needed (the app checks the embedded bank)')
    else:
        check(lib.is_file(), f'shaders/v-{chain}/dmsh_vk.lib (this APK\'s library version)', f'no shaders/v-{chain}/dmsh_vk.lib: the app would ask to build its shaders')
        if 'chain' in rows: check(one('chain') == chain, f'chain row {chain}', f'chain row {one("chain")!r}, the APK loads {chain}')   # (optional row)
        inputs = None
        it = lib.parent / 'inputs.tsv'
        if it.is_file():
            for l in it.read_text(encoding='utf-8').splitlines():
                if l.startswith('inputs\t'): inputs = l.split('\t', 1)[1].strip()
        if prof_row:
            want = prof_row.split('\t')[3]
            check(inputs == want, f'library inputs {inputs} = the APK\'s profile', f'library inputs {inputs}, the APK\'s profile has {want}: the app would build the shaders again')
        else: ok.append(f'library inputs {inputs} (the APK lists no profile row to compare)')
    check(one('packer') == sf.get('NX_COMMIT'), f'packer {one("packer")} = the APK\'s commit', f'packer {one("packer")!r}, the APK was built from {sf.get("NX_COMMIT")}')
    check(one('made_by').startswith('app '), f'made_by {one("made_by")!r}', 'no made_by row: the app would not update its code by itself')
    size = sum(f.stat().st_size for f in pack.rglob('*') if f.is_file())
    out({'title': tid, 'name': one('name'), 'version': one('version'), 'modules': mods, 'ok': ok, 'bad': bad, 'bytes': size})
    if bad: sys.exit(1)


if __name__ == '__main__':
    a = sys.argv[1:]
    try:
        if a[:1] == ['apk'] and len(a) == 3: cmd_apk(a[1], a[2])
        elif a[:1] == ['setup'] and len(a) in (4, 5): cmd_setup(*a[1:])
        elif a[:1] == ['title'] and len(a) == 4: cmd_title(a[1], a[2], a[3])
        elif a[:1] == ['profile'] and len(a) == 3: cmd_profile(a[1], a[2])
        elif a[:1] == ['verify'] and len(a) == 4: cmd_verify(a[1], a[2], a[3])
        else: sys.exit(__doc__ or 'usage: see the header of pc_tools.py')
    except Fail as e:
        print(f'[RED] {e}', flush=True); sys.exit(1)
