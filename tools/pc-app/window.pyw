#!/usr/bin/env python3
# 3decker-NX for Windows: the window. Choose a game, make its .nup, prepare it here, pass it to the phone; every step is in steps.py, every text in lang/.
import ctypes, json, os, queue, sys, threading, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try: ctypes.windll.shcore.SetProcessDpiAwareness(1)   # sharp text on scaled screens
except (AttributeError, OSError): pass
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import i18n, steps

SETTINGS = Path(os.environ.get('NX_PC_SETTINGS') or Path(os.environ.get('LOCALAPPDATA', Path.home())) / '3decker-NX-PC' / 'settings.json')
BLUE, GREY, GREEN, RED = '#1f5fbf', '#5c6570', '#1c7c3c', '#b3261e'


def gb(n): return f'{n / steps.GB:.1f}'


class Window:
    def __init__(self, root):
        self.root, self.q, self.step, self.t0 = root, queue.Queue(), None, 0
        try: self.kept = json.loads(SETTINGS.read_text(encoding='utf-8'))
        except (OSError, ValueError): self.kept = {}
        self.t = i18n.Texts(self.kept.get('language'))
        self.files, self.game, self.pack, self.keys = [], None, None, None
        k = Path.home() / '.switch' / 'prod.keys'   # where the importer looks by itself; the choice of another file is not remembered
        if k.is_file(): self.keys = str(k)
        self.apk = self.kept.get('apk') if self.kept.get('apk') and Path(self.kept['apk']).is_file() else None
        self.folder = self.kept.get('folder')
        self.made = self.kept.get('made') if isinstance(self.kept.get('made'), dict) else {}   # the games prepared: chosen again another day, they can be passed at once
        self.scale = root.winfo_fpixels('1i') / 96
        self.sent = False; self.message = None; self.lines = []; self.with_game = tk.BooleanVar(value=True); self.details = tk.BooleanVar(value=False)
        s = ttk.Style(root); s.theme_use('vista' if 'vista' in s.theme_names() else s.theme_use())
        s.configure('.', font=('Segoe UI', 10)); s.configure('Card.TLabelframe.Label', font=('Segoe UI Semibold', 11), foreground=BLUE)
        s.configure('Title.TLabel', font=('Segoe UI Semibold', 16)); s.configure('Grey.TLabel', foreground=GREY)
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.report_callback_exception = lambda *e: self.crash(''.join(traceback.format_exception(*e)))
        self.body = None; self.build()
        root.after(100, self.pump)

    def save(self):
        try:
            SETTINGS.parent.mkdir(parents=True, exist_ok=True)
            SETTINGS.write_text(json.dumps({'language': self.t.code, 'apk': self.apk, 'folder': self.folder, 'made': self.made}, ensure_ascii=False, indent=1), encoding='utf-8')
        except OSError: pass

    # ---- what is on the window
    def build(self):
        t, px = self.t, lambda n: int(n * self.scale)
        if self.body: self.body.destroy()
        self.root.title(t('title'))
        b = self.body = ttk.Frame(self.root, padding=px(14)); b.pack(fill='both', expand=True); b.columnconfigure(0, weight=1)
        head = ttk.Frame(b); head.grid(sticky='ew'); head.columnconfigure(0, weight=1)
        ttk.Label(head, text=t('title'), style='Title.TLabel').grid(sticky='w')
        ttk.Label(head, text=t('intro'), style='Grey.TLabel').grid(sticky='w')
        names = {v.get('language', c): c for c, v in t.all.items()}
        box = ttk.Combobox(head, values=list(names), state='readonly', width=12); box.set(t('language')); box.grid(row=0, column=1, rowspan=2, sticky='ne')
        box.bind('<<ComboboxSelected>>', lambda e: (t.set(names[box.get()]), self.save(), self.build()))
        self.lang, self.buttons, wrap = box, {}, px(450)
        cards = ttk.Frame(b); cards.grid(sticky='ew'); cards.columnconfigure((0, 1), weight=1, uniform='card')   # two by two: it fits a laptop's screen at 150 %

        def card(n):
            f = ttk.LabelFrame(cards, text=t(f'step{n}'), style='Card.TLabelframe', padding=px(10)); f.columnconfigure(0, weight=1)
            f.grid(row=(n - 1) // 2, column=(n - 1) % 2, sticky='nsew', pady=(px(10), 0), padx=(0, px(10)) if n % 2 else 0)
            return f
        def row(f, *buttons):
            r = ttk.Frame(f); r.grid(sticky='w', pady=(px(6), 0))
            for key, do in buttons:
                self.buttons[key] = ttk.Button(r, text=t(key), command=do); self.buttons[key].pack(side='left', padx=(0, px(6)))
            return r
        def label(f, **k):
            w = ttk.Label(f, wraplength=wrap, justify='left', **k); w.grid(sticky='w'); return w

        c = card(1); label(c, text=t('step1_help'), style='Grey.TLabel'); self.l_files = label(c)
        row(c, ('choose_game', self.choose_game), ('add_files', self.add_files), ('clear', self.clear))
        c = card(2); label(c, text=t('step2_help'), style='Grey.TLabel'); self.l_keys = label(c); self.l_nup = label(c)
        row(c, ('choose_keys', self.choose_keys), ('make_nup', self.make_nup))
        c = card(3); label(c, text=t('step3_help'), style='Grey.TLabel'); self.l_apk = label(c); self.l_pack = label(c)
        row(c, ('choose_apk', self.choose_apk), ('prepare', self.prepare)); row(c, ('prepare_phone_app', lambda: self.prepare(from_phone=True)))
        c = card(4); label(c, text=t('step4_help'), style='Grey.TLabel'); self.l_sent = label(c)
        r = row(c, ('send', self.send)); self.check = ttk.Checkbutton(r, text=t('send_game_too'), variable=self.with_game); self.check.pack(side='left', padx=px(8))

        f = ttk.Frame(b); f.grid(sticky='ew', pady=(px(10), 0)); f.columnconfigure(0, weight=1)
        self.l_folder = ttk.Label(f, style='Grey.TLabel'); self.l_folder.grid(sticky='w')
        for i, (key, do) in enumerate((('change_folder', self.change_folder), ('open_folder', self.open_folder)), 1):
            self.buttons[key] = ttk.Button(f, text=t(key), command=do); self.buttons[key].grid(row=0, column=i, padx=(px(6), 0))
        p = ttk.Frame(b); p.grid(sticky='ew', pady=(px(10), 0)); p.columnconfigure(0, weight=1)
        self.bar = ttk.Progressbar(p, maximum=1000); self.bar.grid(sticky='ew')
        self.b_cancel = ttk.Button(p, text=t('cancel'), command=self.cancel); self.b_cancel.grid(row=0, column=1, padx=(px(8), 0))
        self.l_stage = tk.Label(b, anchor='w', justify='left', wraplength=2 * wrap, font=('Segoe UI', 10)); self.l_stage.grid(sticky='ew', pady=(px(4), 0))
        ttk.Checkbutton(b, text=t('details'), variable=self.details, command=self.show_details).grid(sticky='w')
        self.logbox = ttk.Frame(b); self.logbox.columnconfigure(0, weight=1); self.logbox.rowconfigure(0, weight=1)
        self.log = tk.Text(self.logbox, height=9, wrap='word', font=('Consolas', 9), state='disabled'); bar = ttk.Scrollbar(self.logbox, command=self.log.yview)
        self.log['yscrollcommand'] = bar.set; self.log.grid(sticky='nsew'); bar.grid(row=0, column=1, sticky='ns')
        self.logrow = b.grid_size()[1]
        self.write(*self.lines); self.show_details(); self.refresh()

    def show_details(self):
        if self.details.get(): self.logbox.grid(row=self.logrow, sticky='nsew'); self.body.rowconfigure(self.logrow, weight=1)
        else: self.logbox.grid_remove(); self.body.rowconfigure(self.logrow, weight=0)
        self.root.update_idletasks(); self.root.minsize(self.body.winfo_reqwidth(), self.body.winfo_reqheight()); self.root.geometry('')

    def work(self):
        """The folder for everything this program makes: the chosen one, else 3decker-pc on the game's drive"""
        if self.folder: return Path(self.folder)
        first = self.game or (self.files[0] if self.files else None)
        return Path(Path(first).resolve().anchor if first else HERE.anchor) / '3decker-pc'

    def refresh(self):
        t, busy = self.t, self.step is not None
        self.l_files.configure(text='\n'.join('•  ' + Path(f).name for f in self.files[:6]) + (f'\n… +{len(self.files) - 6}' if len(self.files) > 6 else '') if self.files else t('no_game'))
        self.l_keys.configure(text=t('keys_not_needed') if self.is_nup() else t('keys_ok') if self.keys else t('keys_none'))
        self.l_nup.configure(text=t('nup_ok', name=Path(self.game).name) if self.game else t('nup_none'), foreground=GREEN if self.game else '')
        self.l_apk.configure(text=t('apk_ok', name=Path(self.apk).name) if self.apk else t('apk_none'))
        self.l_pack.configure(text=t('pack_ok') if self.pack else t('pack_none'), foreground=GREEN if self.pack else '')
        self.l_sent.configure(text=t('sent_ok') if self.sent else '', foreground=GREEN)
        self.l_folder.configure(text=t('folder', path=self.work()))
        on = {'choose_game': True, 'add_files': bool(self.files) and not self.is_nup(), 'clear': bool(self.files), 'choose_keys': not self.is_nup(), 'make_nup': bool(self.files and self.keys) and not self.game,
              'choose_apk': True, 'prepare': bool(self.game and self.apk), 'prepare_phone_app': bool(self.game), 'send': bool(self.game and self.pack and self.apk), 'change_folder': True, 'open_folder': True}
        for k, w in self.buttons.items(): w.state(['!disabled' if on[k] and not busy else 'disabled'])
        self.check.state(['disabled' if busy else '!disabled']); self.lang.configure(state='disabled' if busy else 'readonly')
        self.b_cancel.state(['!disabled' if busy and not self.step.stopped else 'disabled'])
        if self.message and not busy: self.stage(t(self.message[0], **self.message[1]), self.message[2])

    def is_nup(self): return bool(self.files) and self.files[0].lower().endswith('.nup')
    def stage(self, text, colour=''): self.l_stage.configure(text=text, fg=colour or 'black')

    def write(self, *lines):
        self.log.configure(state='normal')
        for s in lines: self.log.insert('end', s + '\n')
        n = int(self.log.index('end').split('.')[0])
        if n > 3000: self.log.delete('1.0', f'{n - 2500}.0')
        self.log.see('end'); self.log.configure(state='disabled')

    # ---- the games prepared before: {.nup: its size and time, the pack, the APK it was made with}
    def remember(self):
        try: s = os.stat(self.game)
        except OSError: return
        kept = {k: v for k, v in self.made.items() if isinstance(v, dict) and v.get('pack') != self.pack and k != self.game}   # a pack's folder is its game's: a newer one took its place
        self.made = {**dict(list(kept.items())[-19:]), self.game: {'file': [s.st_size, s.st_mtime_ns], 'pack': self.pack, 'apk': self.apk}}

    def prepared(self):
        """The pack made before from this very .nup with this APK, while it is still there; else None"""
        m = self.made.get(self.game) if self.game else None
        if not isinstance(m, dict) or not self.apk or m.get('apk') != self.apk: return None
        try: s = os.stat(self.game); return m['pack'] if m['file'] == [s.st_size, s.st_mtime_ns] and Path(m['pack'], 'pack.tsv').is_file() else None
        except (OSError, KeyError, TypeError): return None

    # ---- step 1 and the choices
    def choose_game(self):
        p = filedialog.askopenfilenames(parent=self.root, title=self.t('choose_game'), filetypes=[(self.t('type_game'), '*.nsp *.xci *.nsz *.xcz *.nup')])
        if p: self.set_files(p)

    def add_files(self):
        p = filedialog.askopenfilenames(parent=self.root, title=self.t('add_files'), filetypes=[(self.t('type_game'), '*.nsp *.xci *.nsz *.xcz')])
        if p: self.set_files([*self.files, *p])

    def set_files(self, files):
        files = list(dict.fromkeys(str(Path(f)) for f in files))
        nups = [f for f in files if f.lower().endswith('.nup')]
        if nups and len(files) > 1: return self.tell('nup_alone', RED)
        self.files, self.game, self.pack, self.sent, self.message = files, nups[0] if nups else None, None, False, None
        self.pack = self.prepared()
        self.stage(''); self.bar['value'] = 0; self.refresh()

    def clear(self): self.set_files([])

    def choose_keys(self):
        p = filedialog.askopenfilename(parent=self.root, title=self.t('choose_keys'), filetypes=[('prod.keys', '*.keys'), (self.t('type_all'), '*')])
        if p: self.keys = str(Path(p)); self.refresh()

    def choose_apk(self):
        p = filedialog.askopenfilename(parent=self.root, title=self.t('choose_apk'), filetypes=[('APK', '*.apk')])
        if p: self.apk, self.sent = str(Path(p)), False; self.pack = self.prepared(); self.save(); self.refresh()

    def change_folder(self):
        p = filedialog.askdirectory(parent=self.root, title=self.t('change_folder'))
        if p: self.folder = str(Path(p)); self.save(); self.refresh()

    def open_folder(self):
        p = self.work()
        while not p.exists() and p != p.parent: p = p.parent
        os.startfile(p)

    # ---- running a step beside the window
    def start(self, step, then, *a, **k):
        self.message = None; self.sent = False; self.t0 = time.monotonic(); self.lines.clear()
        self.log.configure(state='normal'); self.log.delete('1.0', 'end'); self.log.configure(state='disabled')
        self.step = step
        step.say = lambda s: self.q.put(('line', s)); step.at = lambda *x: self.q.put(('at', *x))
        self.stage(self.t('stage_start')); self.bar.configure(mode='indeterminate'); self.bar.start(15)
        def work():
            try: r = ('done', then, step.run(*a, **k))
            except steps.Cancelled: r = ('cancelled',)
            except steps.Failed as e: r = ('cancelled',) if step.stopped else ('failed', e)
            except Exception as e:
                r = ('cancelled',) if step.stopped else ('failed', steps.Failed('disk_write' if isinstance(e, PermissionError) else 'other', ''.join(traceback.format_exception(e))))
            self.q.put(r)
        threading.Thread(target=work, daemon=True).start(); self.refresh()

    def make_nup(self):
        def then(nup): self.game = nup; self.tell('done_nup', GREEN)
        self.start(steps.Nup(), then, self.files, self.keys, self.work() / 'nup')

    def prepare(self, from_phone=False, code_only=False):
        avail = steps.memory()[1]
        if avail < 6 * steps.GB and not messagebox.askyesno(self.t('title'), self.t('ask_memory', free=gb(avail)), parent=self.root): return
        def then(r): self.pack, self.apk = r['pack'], r['apk']; self.remember(); self.save(); self.tell('done_version' if r['unknown_version'] else 'done_code' if code_only else 'done_pack', RED if r['unknown_version'] else GREEN)
        self.last = (from_phone,); self.start(steps.Prepare(), then, self.game, None if from_phone else self.apk, self.work(), code_only)

    def send(self):
        if not messagebox.askokcancel(self.t('title'), self.t('ask_send'), parent=self.root): return
        def then(r): self.sent = True; self.tell('done_send_left' if r['left'] else 'done_send', GREEN)
        self.start(steps.Send(), then, self.game, self.pack, self.apk, self.work(), self.with_game.get())

    def cancel(self):
        if self.step: self.stage(self.t('stage_cancel')); self.b_cancel.state(['disabled']); threading.Thread(target=self.step.cancel, daemon=True).start()

    def tell(self, key, colour='', **k): self.message = (key, k, colour); self.stage(self.t(key, **k), colour)

    def pump(self):
        try:
            for _ in range(500): self.event(self.q.get_nowait())
        except queue.Empty: pass
        self.root.after(100, self.pump)

    def event(self, e):
        if e[0] == 'line': self.lines.append(e[1]); del self.lines[:-2500]; return self.write(e[1])
        if e[0] == 'at':
            if self.step is None or self.step.stopped: return
            _, stage, done, total = (*e, 0, 0)[:4]
            if total:
                self.bar.stop(); self.bar.configure(mode='determinate'); self.bar['value'] = 1000 * done / total
            elif str(self.bar['mode']) != 'indeterminate': self.bar.configure(mode='indeterminate'); self.bar.start(15)
            m = int((time.monotonic() - self.t0) / 60)
            return self.stage(self.t('stage_' + stage) + (f'  {100 * min(done, total) // total} %' if total else '') + '   ' + self.t('minutes', n=m))
        self.step = None; self.bar.stop(); self.bar.configure(mode='determinate'); self.bar['value'] = 1000 if e[0] == 'done' else 0
        if e[0] == 'done': e[1](e[2])
        elif e[0] == 'cancelled': self.tell('cancelled')
        else:
            x = e[1]; more = {k: gb(v) if k in ('need', 'free') else v for k, v in x.more.items()}
            key = 'error_' + x.code if self.t.has('error_' + x.code) else 'error_other'
            self.tell(key, RED, **more)
            if x.detail: self.lines.append(x.detail); self.write(x.detail)
            self.refresh()
            if x.code == 'oodle' and messagebox.askyesno(self.t('title'), self.t('ask_code_only'), parent=self.root): return self.prepare(*self.last, code_only=True)
            if x.code != 'oodle': messagebox.showerror(self.t('title'), self.t(key, **more), parent=self.root)
        self.refresh()

    def crash(self, text): self.lines.append(text); self.write(text); self.tell('error_other', RED)

    def close(self):
        if self.step:
            if not messagebox.askyesno(self.t('title'), self.t('ask_close'), parent=self.root): return
            s = self.step; s.cancel()
            for _ in range(100):   # let the step take its half files away
                try:
                    while self.q.get_nowait()[0] not in ('done', 'failed', 'cancelled'): pass
                    break
                except queue.Empty: self.root.update(); time.sleep(0.1)
        try: steps.stop_server()
        except Exception: pass
        self.root.destroy()


def main():
    root = tk.Tk()
    try: root.iconbitmap(default=str(steps.REPO.parent / '3decker-NX PC.exe'))   # the program's own icon on the window and the taskbar (from a clone there is none)
    except tk.TclError: pass
    w = Window(root)
    if len(sys.argv) > 1: w.set_files(sys.argv[1:])   # files dropped on the program's icon
    root.mainloop()


if __name__ == '__main__': main()
