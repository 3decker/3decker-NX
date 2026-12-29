# 3decker-NX for Windows: the three steps without the window (the tests run them so). Each step is one of the project's own scripts, run as a program:
#   Nup      make_nup.py -> peanuts/scripts/peanuts_build.py -> nximport_cli (dm/peanuts/import)
#   Prepare  tools/pc-prep/prep.ps1 with the tools of the player's own APK
#   Send     peanuts/scripts/push-pack.py --game-only (the .nup) and prep.ps1 -PushOnly (the pack), over adb
# A step writes under a name that does not look finished and gives the result its name at the end; cancel ends the step's programs (a Windows job) and removes the rest.
import ctypes, json, os, re, shlex, shutil, socket, subprocess, sys, threading, time, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PREP = REPO / 'tools' / 'pc-prep' / 'prep.ps1'
PUSH = REPO / 'peanuts' / 'scripts' / 'push-pack.py'
RUNTIME = Path(os.environ.get('NX_PC_RUNTIME') or REPO.parent / 'runtime')   # beside the packaged repository files (make_package.py); from a clone: absent, or NX_PC_RUNTIME
GAME_EXTS = ('.nsp', '.xci', '.nsz', '.xcz')
PHONE_GAMES = '/sdcard/3decker-NX/Games/Switch'   # the app's own games folder (dev.peanuts.folders.OwnFolder)
GB = 1 << 30
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
RE_SPLIT = re.compile(r'^progress: (\d+)/(\d+)')              # the packer's lines, as scripts/pack_gui.py reads them
RE_BUILD = re.compile(r'^progress (\d+) (\d+)')
RE_MOD = re.compile(r'^  (\S+): (rewriting|done|unchanged)')
RE_IMPORT = re.compile(r'^\s*\[\s*[\d.]+s\]\s+(.*?)\s+(\d+) / (\d+) MiB')


class Failed(Exception):
    """A step stopped: code names the text (lang: error_<code>), detail is the tools' own words"""
    def __init__(self, code, detail='', **k): super().__init__(code); self.code, self.detail, self.more = code, detail, k


class Cancelled(Exception): pass


# ---- the programs this one brings, or finds
def tool(name, *others):
    for p in (RUNTIME / 'bin' / name, *others):
        if p and Path(p).is_file(): return Path(p)
    w = shutil.which(name)
    return Path(w) if w else None


def importer(): return tool('nximport_cli.exe', os.environ.get('NX_IMPORTER'), REPO / 'peanuts/.build/nximport/nximport_cli.exe')
def adb_path():
    given = os.environ.get('NX_PC_ADB')   # the tests' stand-in
    return Path(given) if given else tool('adb.exe', Path(os.environ.get('LOCALAPPDATA', '.')) / 'Android/Sdk/platform-tools/adb.exe')
def python():
    p = Path(sys.executable)
    return str(p.with_name('python.exe') if p.name.lower() == 'pythonw.exe' else p)


# ---- the PC
def memory():
    """(total, available) bytes"""
    class M(ctypes.Structure): _fields_ = [('n', ctypes.c_uint32), ('load', ctypes.c_uint32)] + [(f'v{i}', ctypes.c_uint64) for i in range(7)]
    m = M(); m.n = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.v0, m.v1


def disk_free(p):
    p = Path(p)
    while not p.exists() and p != p.parent: p = p.parent
    return shutil.disk_usage(p).free


def size_of(p):
    p = Path(p)
    return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob('*') if f.is_file())


def spread(avail, cpus=None):
    """(modules rewritten at once, shader workers, shader processes) for the memory there is: a rewriter of a large game takes up to 5 GB, a shader worker under 1"""
    cpus, gb = cpus or os.cpu_count() or 4, avail / GB
    return max(1, min(6, int(gb // 5))), max(2, min(cpus - 4, int(gb))), 'auto' if gb >= 12 else '3'


def prepare_space(root, game):
    """What preparing needs on the work drive: the pack and its work files (an estimate from the game's size), and the APK's tools the first time"""
    return max(4 * GB, min(16 * GB, size_of(game) // 2)) + (0 if any(Path(root, 'tools').glob('*/.unpacked')) else 3 * GB)


# ---- running a program so that a cancel ends it with everything it started
class Job:
    def __init__(self):
        k = self.k = ctypes.WinDLL('kernel32', use_last_error=True); H = ctypes.c_void_p
        k.CreateJobObjectW.restype = H; k.CreateJobObjectW.argtypes = [H, H]
        k.SetInformationJobObject.argtypes = [H, ctypes.c_int, H, ctypes.c_uint32]
        k.AssignProcessToJobObject.argtypes = [H, H]; k.TerminateJobObject.argtypes = [H, ctypes.c_uint]; k.CloseHandle.argtypes = [H]
        self.h = k.CreateJobObjectW(None, None)
        info = (ctypes.c_uint64 * 18)(); info[2] = 0x2000   # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, LimitFlags: kill on close (also when this program ends in any way)
        if not self.h or not k.SetInformationJobObject(self.h, 9, info, ctypes.sizeof(info)): raise OSError('no job object')

    def add(self, p):
        if not self.k.AssignProcessToJobObject(self.h, int(p._handle)): p.kill(); raise OSError('the program could not be put in a job')

    def end(self): self.k.TerminateJobObject(self.h, 1)
    def close(self): self.k.CloseHandle(self.h)


class Step:
    """One running step. say(line): the log; at(stage, done, total): the progress (total 0: unknown). run() returns the result, or raises Failed / Cancelled"""
    def __init__(self, say=lambda s: None, at=lambda stage, done=0, total=0: None):
        self.say, self.at, self.job, self.stopped, self.lock = say, at, None, False, threading.Lock()

    def cancel(self):
        with self.lock:
            self.stopped = True
            if self.job: self.job.end()

    def check(self):
        if self.stopped: raise Cancelled

    def program(self, cmd, line, env=None, tick=None):
        """Runs cmd, gives each output line (\\r ends one too: progress) to line(); returns the exit code"""
        self.check()
        path = os.pathsep.join([str(d) for d in {adb_path().parent if adb_path() else None} if d] + [os.environ.get('PATH', '')])
        env = {**os.environ, 'PATH': path, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1', **(env or {})}
        for k in ('PYTHONHOME', 'PYTHONPATH'): env.pop(k, None)
        if (RUNTIME / 'bin/libzbicdec.dll').is_file(): env['DM_ZBIC_LIB'] = str(RUNTIME / 'bin/libzbicdec.dll')   # the packer's decoder for the newest games' modules (dm/tools/nso.py)
        job = Job()
        try:
            with self.lock:
                if self.stopped: raise Cancelled
                p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
                job.add(p); self.job = job
            done = threading.Event()
            if tick:
                def ticks():
                    while not done.wait(1): tick()
                t = threading.Thread(target=ticks, daemon=True); t.start()
            try:
                buf = b''
                while b := p.stdout.read1(65536):
                    *whole, buf = re.split(rb'[\r\n]+', buf + b)
                    for w in whole:
                        if w: line(w.decode('utf-8', 'replace'))
                if buf: line(buf.decode('utf-8', 'replace'))
                code = p.wait()
            finally:
                done.set()
                if tick: t.join(5)
                p.stdout.close()
        finally:
            with self.lock: self.job = None
            job.close()
        self.check()
        return code


def remove(p):
    """Removes a file or folder this program made, waiting a little for programs that are just ending"""
    for _ in range(20):
        if not os.path.lexists(p): return
        try: shutil.rmtree(p) if os.path.isdir(p) else os.unlink(p)
        except OSError: time.sleep(0.25)


class Nup(Step):
    KEYS = (('has no header_key', 'keys_bad'), ('has no key_area_key_application_00', 'keys_bad'), ('wrong header key, or not a dump?', 'keys_other'),   # the importer's words (dm/peanuts/import/nx_nca.c)
            ('prod.keys has no titlekek_', 'keys_old'), ('prod.keys has no key_area_key_', 'keys_old'))

    def run(self, files, keys, out):
        exe = importer()
        if not exe: raise Failed('no_importer')
        self.plan, res, partial, red, wrong = None, {}, None, [], None
        def line(s):
            nonlocal partial, wrong
            s = s.replace(str(keys), '<prod.keys>')   # the importer names the file it could not use, and a player may copy these lines into a report
            if s.startswith('@@'):
                d = json.loads(s[2:])
                if 'plan' in d: self.plan = d['plan']; self.say(f'{self.plan["name"]} ({self.plan["title"]})')
                elif 'partial' in d: partial = d['partial']
                else: res.update(d)
            elif m := RE_IMPORT.match(s): self.at('nup', int(m[2]), int(m[3]))
            else:
                self.say(s); wrong = wrong or next((c for w, c in self.KEYS if w in s), None)
                if '[RED]' in s: red.append(s)
        self.at('read')
        try: code = self.program([python(), '-u', HERE / 'make_nup.py', '--importer', exe, '--keys', keys, '--out', out, *files], line)
        finally:
            if partial: remove(partial)
        if 'done' in res and not code: return res['done']
        error = res.pop('error', 'import')
        raise Failed(wrong if wrong and error in ('unreadable', 'import') else error, '\n'.join(red), **res)


class Prepare(Step):
    CODE = (('Oodle', 'oodle'), ('only the phone can save them', 'oodle'), ('this version cannot be played', 'game_version'), ('has no profile for', 'no_profile'), ('only the phone does that', 'phone_only'), ('retail (encrypted)', 'encrypted'), ('no translator for this app', 'old_program'),
            ('exactly one phone', 'phone'), ('is not installed on the phone', 'no_app'), ('is not a 3decker-NX APK', 'apk'), ('not a 3decker-NX APK', 'apk'), ('no Switch 2 side', 'no_profile'),
            ('MemoryError', 'memory'), ('No space left', 'disk_full'), ('cannot be read', 'game'), ('File is not a zip file', 'apk'), ('was not found', 'tools'), ("none of the profile's builds", 'game_version'))

    def prep(self, args, tick=None, env=None):
        """prep.ps1 with the programs of this one -> its lines; raises Failed with the words of its last [RED] line"""
        said, self.log = [], None
        def line(s):
            said.append(s); self.say(s)
            if s.startswith('log  -> '): self.log = s[8:].strip()
            elif s.startswith('copying the installed APK'): self.at('apk')
            elif s.startswith('unpacking the'): self.at('unpack')
            elif s.startswith('== copy to the phone'): self.at('send_pack')
        cmd = ['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', PREP, *args, '-Python', python()]
        if adb_path(): cmd += ['-Adb', adb_path()]
        if (RUNTIME / 'dotnet/dotnet.exe').is_file(): cmd += ['-Dotnet', RUNTIME / 'dotnet']
        if (RUNTIME / 'translators').is_dir(): cmd += ['-Translators', RUNTIME / 'translators']
        if v := tool('spirv-val.exe'): cmd += ['-SpirvVal', v]
        code = self.program(cmd, line, env=env, tick=tick)
        self.tail = '\n'.join(said[max([i for i, s in enumerate(said) if '[RED]' in s], default=max(0, len(said) - 5)):])   # the last [RED] line and what adb said with it
        if code:
            red = [s.split('[RED]', 1)[1].strip() for s in said if '[RED]' in s]
            text = '\n'.join(red) or '\n'.join(said[-5:])
            raise Failed(next((c for w, c in self.CODE if w in text), 'prepare'), text)
        return said

    def follow(self):   # the packer's own log, for a finer progress than prep.ps1 prints
        if not self.log: return
        try:
            with open(self.log, 'rb') as f:
                f.seek(max(0, os.path.getsize(self.log) - 4096)); tail = f.read().decode('utf-8', 'replace').splitlines()
        except OSError: return
        for s in reversed(tail):
            if m := RE_BUILD.match(s): return self.at('shaders', int(m[1]), int(m[2]))
            if m := RE_SPLIT.match(s): return self.at('split', int(m[1]), int(m[2]))
            if RE_MOD.match(s): return self.at('rewrite')

    def run(self, game, apk, root, code_only=False):
        """apk None: the one installed on the phone. -> {'pack': folder, 'apk': file}"""
        packs = Path(root) / 'packs'; packs.mkdir(parents=True, exist_ok=True)
        need, free = prepare_space(root, game), disk_free(root)
        if free < need: raise Failed('disk', need=need, free=free, where=str(root))
        rewrite, j, shards = spread(memory()[1])
        part = packs / f'.partial-{uuid.uuid4().hex[:8]}'
        self.at('tools')
        try:
            args = ['-Game', game, '-Root', root, '-Out', part, '-J', j, '-RewriteJ', rewrite, '-Shards', shards, *(['-CodeOnly'] if code_only else []), *(['-Apk', apk] if apk else ['-FromPhone'])]
            said = self.prep(args, self.follow)
            if not (part / 'pack.tsv').is_file(): raise Failed('prepare', 'no pack.tsv')
            title = next(l.split('\t')[1] for l in (part / 'pack.tsv').read_text(encoding='utf-8').splitlines() if l.startswith('title_id\t')).strip().upper()
            if not re.fullmatch('[0-9A-F]{16}', title): raise Failed('prepare', f'title {title!r}')
            final, old = packs / title, packs / f'.old-{uuid.uuid4().hex[:8]}'
            if final.exists(): os.rename(final, old)
            os.rename(part, final); remove(old)
            used = next((m[1] for s in said if (m := re.match(r'APK \S+ \S+ \((.*)\)$', s))), apk)
            try: unknown = "is none of the profile's builds" in Path(self.log).read_text(encoding='utf-8', errors='replace')
            except (OSError, TypeError): unknown = False
            return {'pack': str(final), 'apk': str(used), 'unknown_version': unknown}   # made, but the app does not know this version of the game
        finally: remove(part)


class Send(Prepare):
    LOST = re.compile(r"device '[^']*' not found|device (still )?(offline|connecting)|no devices/emulators|couldn't read from device|failed to read copy response|connection reset|error: closed|the phone stopped answering", re.I)
    WHY = (('the phone would not take it', 'version'), ('the app cannot read what was copied', 'no_access'), ("does not show the apps' folders", 'no_access'), ('went missing on the phone', 'incomplete'), ('lost while the new pack was put in place', 'lost_swap'), ('could not be deleted or renamed', 'cannot_delete'), ('has not been opened on the phone', 'open_app'),
           ('is not installed on the phone', 'no_app'))   # phone.ps1's words, each said only after the phone did answer
    SAID = (('No space left', 'phone_space'), ('Disk quota', 'phone_space'), ('Permission denied', 'phone_denied'), ('Operation not permitted', 'phone_denied'), ('Read-only file system', 'phone_denied'))

    def cause(self, serial, text, other='send'):
        """The code of a copy that stopped: "check the cable" (lost) only when the phone is not there any more, or adb's own words say that it went away"""
        words = '\n'.join(l for l in text.splitlines() if not re.match(r'(\[RED\] )?adb (failed: adb |-s )|\+ adb ', l.strip()))   # not the command, which has the game's name in it
        if why := next((c for w, c in self.WHY if w in words), None): return why
        try: state = self.adb('-s', serial, 'get-state', timeout=15)[1]
        except (OSError, subprocess.SubprocessError): state = 'device'   # adb does not answer: its earlier words decide
        if 'unauthorized' in state: return 'unauthorized'
        if state.splitlines()[-1:] != ['device']: return 'lost'
        return next((c for w, c in self.SAID if w in words), None) or ('lost' if self.LOST.search(words) else other)

    def adb(self, *a, timeout=30):
        r = subprocess.run([str(adb_path()), *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
        return r.returncode, (r.stdout + r.stderr).strip()

    def phone(self):
        """The serial of the one phone that is ready; raises Failed with what to do otherwise"""
        if not adb_path(): raise Failed('no_adb')
        start_server()
        rows = [l.split('\t') for l in self.adb('devices')[1].splitlines() if '\t' in l]
        ready = [r[0] for r in rows if r[1] == 'device']
        if len(ready) == 1: return ready[0]
        if ready: raise Failed('phones')
        raise Failed('unauthorized' if any(r[1] == 'unauthorized' for r in rows) else 'no_phone')

    def run(self, game, pack, apk, root, with_game=True):
        self.at('phone')
        if not (Path(pack) / 'pack.tsv').is_file(): raise Failed('no_pack')
        serial = self.phone(); self.check()
        send_game = with_game and Path(game).suffix.lower() == '.nup'
        need = size_of(pack) + (size_of(game) if send_game else 0) + GB // 2
        cells = (self.adb('-s', serial, 'shell', 'df -k /sdcard')[1].splitlines() or [''])[-1].split()
        if len(cells) > 3 and cells[3].isdigit() and int(cells[3]) * 1024 < need: raise Failed('phone_full', need=need, free=int(cells[3]) * 1024)
        side, left = [], []   # where prep.ps1 said the pack goes; its line about a part of the old pack that stayed
        try:
            if send_game:
                total, remote = size_of(game), f'{PHONE_GAMES}/{Path(game).name}'
                self.at('send_game', 0, total >> 20)
                red, said = [], []
                def line(s):
                    self.say(s); said.append(s); del said[:-20]
                    if '[RED]' in s: red.append(s.split('[RED]', 1)[1].strip())
                def tick():
                    try: n = self.adb('-s', serial, 'shell', shlex.join(['stat', '-c', '%s', remote + '.tmp']), timeout=10)[1]
                    except (OSError, subprocess.SubprocessError): return
                    if n.isdigit(): self.at('send_game', int(n) >> 20, total >> 20)
                code = self.program([python(), '-u', PUSH, '--game-only', '--game', game, '--dest', PHONE_GAMES, '--serial', serial], line, tick=tick)
                if code: raise Failed('other_file' if red and 'another file' in red[-1] else self.cause(serial, '\n'.join(said[max([i for i, s in enumerate(said) if s.startswith('+ adb ')], default=0):])), '\n'.join(red))
            self.at('send_pack')
            keep = self.say
            def say(s):
                if s.startswith('== copy to the phone: '): side.append(s.split(': ', 1)[1].strip())
                if s.startswith('== left: '): left.append(s)
                keep(s)
            self.say = say
            try: self.prep(['-Game', game, '-Apk', apk, '-Root', root, '-Out', pack, '-PushOnly'], env={'ANDROID_SERIAL': serial})   # this phone, also when another is plugged in meanwhile
            except Failed as e:
                ours = e.code not in ('prepare', 'disk_full', 'phone', 'no_app') and 'adb failed' not in self.tail   # stopped before the phone was asked: the APK, the game, a tool
                raise Failed(e.code if ours else self.cause(serial, self.tail, 'phone' if e.code == 'phone' else 'send'), e.detail) from None
            finally: self.say = keep
            return {'game': remote if send_game else '', 'left': bool(left)}
        except BaseException:
            for p in ([f'{PHONE_GAMES}/{Path(game).name}.tmp'] if send_game else []) + [t + '.partial' for t in side]:   # only the half copies this step made; the next copy clears them too
                try: self.adb('-s', serial, 'shell', shlex.join(['rm', '-rf', p]), timeout=20)
                except (OSError, subprocess.SubprocessError): pass
            raise


# ---- adb's own server: started outside a step (a cancel must not end it for other programs), ended with the window when it was this program that started it
_started = False
def start_server():
    global _started
    if os.environ.get('NX_PC_ADB'): return
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex(('127.0.0.1', 5037)) == 0: return
    subprocess.run([str(adb_path()), 'start-server'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, creationflags=NO_WINDOW)
    _started = True


def stop_server():
    if _started: subprocess.run([str(adb_path()), 'kill-server'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, creationflags=NO_WINDOW)
