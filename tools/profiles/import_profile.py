#!/usr/bin/env python3
"""Brings game profiles of other open projects into dm/games (Switch 1) or s2/dm/games (Switch 2), and puts each on the lists a game has to be on.

  python -I tools/profiles/import_profile.py files <clone> <rev> <title ID> ...   the profile's files (the source is imported.tsv's)
  python -I tools/profiles/import_profile.py lists [<title ID> ...]               every list, from the profile and imported.tsv (a second run changes nothing)
  python -I tools/profiles/import_profile.py check                                every row's game is here, says it is not tested, and is on its lists

imported.tsv has one row a game: what the tool cannot read in the profile (who made it, where they ran it, what a player should know). Write the row first.

Sources:
  kits       davdxpx/peanuts-kits, kits/<id>/: profile/game.tsv, profile/smoke.tsv, README.md and shaders/base/*.tsv. runtime.toml holds nothing game.tsv does not
             (it is made from it), so it is not brought. GPL-3.0-only.
             kits#<n> is its open pull request <n>: <rev> is that request's commit, and the links go to it.
  peanuts#<n>  igawa6/peanuts-native's open pull request <n>, games/<id>/ (peanuts-dm#<n>: dm/games/<id>/, a request older than its layout of 2026-12-17): the same files, the tables
             beside game.tsv. GPL-3.0-or-later.
  nxnative   seedds/nxnative, dm/games/<id>/: game.tsv, README.md, pso_manifest.tsv(.gz). No shader tables: Prepare takes the dump's (ShaderLibs.adoptSplitTables). MIT.
             nxnative#<n> is its open pull request <n>, as for kits#<n>.
  nx2android shirai91/nx2android, its nxnative/ folder alone (MIT; the rest of that repository has no licence, nothing of it is taken).
  <source>@<user>  a fork's own branch: <rev> is that commit, which the source repository also serves (one fork network), so the links go there.
  nx2arm     zFitness/nx2arm, its nxnative/ folder: an Android app, as nx2android. GPL-3.0-or-later.
  nxhost     NamelessSaint8/nxhost, games/<id>/: an Android app after nx2android, with an android.tsv a game and its tables. Its README says games/ is MIT, under nxnative's notice (engine/LICENSE).
  peanuts-mit  the same repository while its LICENSE was MIT alone (2026-12-06), dm/games/<id>/.
  zn51       ZeroNoir51/Peanuts-Native-ZN51, games/<id>/: Peanuts Native with its own additions, the files of peanuts#<n>. GPL-3.0-or-later.
  nxstudio, nxandroid, nxfifa, nxdw8, suryaplay   forks of nxnative with a repository of their own (RobiiAragon/NX-Port-Studio, triasbrata/nxnative-android, Jeb0978/fifa22-nxnative and
             ZerrionGao/nxnative, MIT; xyraport/SuryaPlay, GPL-3.0-or-later), each for the games only it has.
  polar, switchu   hidayat077/Polar (its branch experimental/fixes) and aidencantcode/SwitchUNative, dm/games/<id>/, for a game only they have a profile of: the same files, with their tables. MIT.
  ibuhs      ibuhs/FC24iOS, patches/: changes to NX 18 (kencalx/NX18, MIT), which the README offers under the same MIT terms; the profile is the new files one of them adds to dm/games/<id>/.
  zfconfigs  zFitness/nx2a-config-packages, configs/<id>/: included with the author's permission, for the games listed here alone (its games came by hand, not with `files`).
  cowkillers CowKillers/heaven-dust-nx2android, profile/<id>/: included with the author's permission, for the games listed here alone (its games came by hand, not with `files`).
  quinaport  quinaaa/quinaport-android (QuinaPort, an Android app after Banana Native), dm/games/<id>/, for the two Koei Tecmo games only it has: the files of nxnative, with their tables.
             Its README says the app as a whole is GPL-3.0-or-later.
  shellkit   a .pnk a player made from their own game with delusional-png/shellkit and gave us: no repository has it. <clone> is a local one with the unpacked file in kits/<id>/, and the
             profile's "commit" is the file's SHA-256 (kits/<id>/sha256), its first 8 digits. GPL-3.0-only, as its kit.toml says.

A profile is refused, with nothing written, when its game.tsv has a key no code here reads, its shader_map.tsv names a kind of source no reader here writes
(peanuts/tests/test_profile_sources.py has both checks), or its folder has a file this tool does not know (a patches.py, a reader): those need a person. A patches.tsv (rows the packer checks against the
build and its bytes) comes along: read it first. What another project's profile says that this app can do without is in KEYS_LEFT, FILES_LEFT and ANDROID_LEFT below, each with why:
it is left out, and game.tsv and README.md say so. Tables their author calls a sample of the game's shaders (PARTIAL) are left out too: Prepare then takes the dump's own.
imported.tsv's last columns: name (where two programs of a collection share one) and set (rows its author's notes give and game.tsv does not: glslc_outputs=2). A patches.py is code: write its cuts as the profile's patches.tsv here first, by hand, and the tool then leaves the patches.py out.
Code that rows cannot say stays a patches.py: put the read copy here first, and it is kept.

imported_changes.tsv has what a person decided after reading a profile, one row each: `left <key or file name>` is not brought, `added <row>` goes at the end of game.tsv
(` | ` stands for a tab). The reason goes in game.tsv beside it and in the README's note."""
import csv
import gzip
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LIST = Path(__file__).with_name('imported.tsv')
CHANGES = Path(__file__).with_name('imported_changes.tsv')
sys.path[:0] = [str(REPO / 'peanuts/tests'), str(REPO / 'dm/tools')]
SIDES = {'1': ('Switch 1', 'dm'), '2': ('Switch 2', 's2/dm')}
SOURCES = {'kits': ('davdxpx/peanuts-kits', 'GPL-3.0-only', 'kits', 'dev'), 'nxnative': ('seedds/nxnative', 'MIT', 'dm/games', 'main'),
           'nx2android': ('shirai91/nx2android', 'MIT', 'nxnative/dm/games', 'main'),
           'peanuts': ('igawa6/peanuts-native', 'GPL-3.0-or-later', 'games', 'dev'), 'peanuts-dm': ('igawa6/peanuts-native', 'GPL-3.0-or-later', 'dm/games', 'dev'),
           'polar': ('hidayat077/Polar', 'MIT', 'dm/games', 'experimental/fixes'), 'switchu': ('aidencantcode/SwitchUNative', 'MIT', 'dm/games', 'main'),
           'nx2arm': ('zFitness/nx2arm', 'GPL-3.0-or-later', 'nxnative/dm/games', 'main'), 'nxstudio': ('RobiiAragon/NX-Port-Studio', 'MIT', 'dm/games', 'main'),
           'peanuts-mit': ('igawa6/peanuts-native', 'MIT', 'dm/games', 'dev'),
           'zn51': ('ZeroNoir51/Peanuts-Native-ZN51', 'GPL-3.0-or-later', 'games', 'main'),
           'nxhost': ('NamelessSaint8/nxhost', 'MIT', 'games', 'main'),
           'nxandroid': ('triasbrata/nxnative-android', 'MIT', 'dm/games', 'main'), 'suryaplay': ('xyraport/SuryaPlay', 'GPL-3.0-or-later', 'dm/games', 'main'),
           'nxfifa': ('Jeb0978/fifa22-nxnative', 'MIT', 'fifa-build-profile', 'main'), 'nxdw8': ('ZerrionGao/nxnative', 'MIT', 'Games/dw8/profile', 'main'),
           'ibuhs': ('ibuhs/FC24iOS', 'MIT', 'patches', 'main'),
           'zfconfigs': ('zFitness/nx2a-config-packages', "included with the author's permission", 'configs', 'main'),
           'cowkillers': ('CowKillers/heaven-dust-nx2android', "included with the author's permission", 'profile', 'main'),
           'eastward': ('Itsneslab/Eastward-Custom-Android', 'GPL-3.0-or-later', 'dm/games', 'main'),
           'quinaport': ('quinaaa/quinaport-android', 'GPL-3.0-or-later', 'dm/games', 'main'),
           'shellkit': ('delusional-png/shellkit', 'GPL-3.0-only', 'kits', 'main')}
APPS = ('nx2android', 'nx2arm', 'nxhost')   # Android apps of their own, with an android.tsv a game
MAC = {'ibuhs': 'a Mac and an iPhone', 'nxnative': 'a Mac', 'nxstudio': 'a Mac', 'nxdw8': 'a Mac', 'nxfifa': 'an iPhone'}   # where the runs are of a source that has none on Android
TOO = 'on Android too: '   # how `ran` starts when another app ran the same build on Android from a profile of its own
OWN = {'quinaport': 'QuinaPort', 'eastward': 'Eastward Custom', 'nxandroid': 'nxnative-android', 'suryaplay': 'SuryaPlay', 'kits': 'Peanuts Native', 'peanuts': 'Peanuts Native', 'peanuts-dm': 'Peanuts Native', 'polar': 'Polar', 'switchu': 'SwitchUNative', 'shellkit': 'Peanuts Native', 'zn51': 'Peanuts Native', 'peanuts-mit': 'Peanuts Native'}   # where its authors run a source's profiles on Android
TABLES = {'shader_map.tsv', 'shader_map.tsv.conflicts.tsv', 'shader_facts.tsv', 'shader_facts_manual.tsv', 'shader_pairs.tsv', 'shader_pairs_optional.tsv', 'pso_pairs.tsv',
          'pso_pairs_optional.tsv', 'pso_manifest.tsv', 'shader_files.tsv', 'shader_optional.tsv', 'bf_want.tsv', 'dual_want.tsv', 'geo_mesh.tsv', 'smoke.tsv', 'patches.tsv'}
LEFT = {'kit.toml', 'NOTES.tsv', 'tests.toml', 'runtime.toml', 'shader_seen.tsv', 'readiness.tsv', 'gl_capture.tsv'}   # the kit's own packaging; nxnative's shader_seen.tsv and gl_capture.tsv are a Mac library's selections
GL_TABLES = ('bf_want.tsv', 'pso_manifest.tsv', 'shader_facts.tsv', 'shader_map.tsv', 'shader_map.tsv.conflicts.tsv', 'shader_pairs.tsv')   # Balatro's, header alone
KEYS_LEFT = {   # game.tsv keys of other projects this app can do without, and why
    'program_of': 'how the Mac packs a collection in one app: here each program has its own profile and pack',
    'launch_param': 'the Mac starts a program without its selector: here the selector starts it, or the player opens its card',
    'mem_39bit': 'where the Mac may place memory: an Android app has 39 bits of addresses anyway',
    'require_base_update': "the build rows already name the versions taken",
    'fps_max': 'the highest rate its own launcher offers',
    'fps_ceiling': 'the first choice of its own frame rate menu',
    'display_name': 'a name for its own launcher', 'name_ko': 'a name for its own launcher',
    'app_repo': 'a page for its own launcher', 'app_icon': 'colours for its own launcher', 'app_name': 'a name for its own launcher',
    'shader_glslc_capture': "its name for this app's `glslc_outputs`", 'touch_zlzr': 'two buttons on its own touch pad: this app draws them already',
    **dict.fromkeys(('nvn_tex_base', 'nvn_tex_slots', 'nvn_samp_base', 'nvn_img_base', 'nvn_img_slots', 'nvn_ssbo_bases'), 'the places every game has here (`dm/gfx/nvn/dmsh_abi.h`)'),
    'sb_unbounded': 'speed alone, on its own graphics layer',
}
# keys whose author says the shader tables are a sample of the game's shaders, or were merged by rules this app does not have
PARTIAL = {('shader_scan', 'full'), ('shader_coverage', 'partial'), ('ue_dlc_shaders', 'on'), ('ue_shader_duplicates', 'last')}
FILES_LEFT = {   # files of other projects this app can do without, and why
    'feral_defaults.tsv': "the author's first graphics settings: the game writes its own", 'ini_defaults.tsv': "the author's first settings: the game writes its own",
    'kt_defaults.tsv': "the author's 60 fps setting: the game keeps its own rate", 'gro_defaults.tsv': "the author's 60 fps setting: the game keeps its own rate",
    'fps_locks.tsv': "the author's frame rate change: the game keeps its own rate", 'vk_prewarm.bin': 'pipelines to build before the first picture: they are built when first drawn',
    'launcher_theme.json': "the colours of its author's own launcher", 'costumes.inc': "costumes of a mod, added by its author's own app",
    'runtime_android.c': "code of its author's own app: a mod's costumes and one switch for heavy scenes",
    'dmsh_chain.h': None, 'vk_capture.tsv': None, 'vk_delta.tsv': None, 'pc_build.tsv': None, 'INPUT_ASSESSMENT.md': None, 'shader_answers.tsv': None, 'edges.tsv': None}   # None: the author's own bookkeeping, nothing to say
ANDROID_LEFT = {   # android.tsv's switches of nx2android's own graphics and movie code, which is not ours, and what they are for there
    'DM_FPS_CHOICE': 'a frame rate choice in its menu', 'DM_FRAME_RATE_MENU': 'a frame rate choice in its menu', 'DM_VK_GPL_PREP_MAX': 'how many pipelines it prepares ahead',
    'DM_VK_INVAL_KEEP': 'speed of its memory copies', 'DM_VK_X_FENCES': 'speed of its waits', 'DM_VK_ASYNC_PIPE': 'its pipelines built aside', 'DM_VK_DEFER_CLEAR': 'speed of its clears',
    'DM_VK_FRONT': 'an order of its own draws', 'DM_VK_STORAGE_USAGE': 'how it makes textures: this app decides that itself', 'DM_VK_GPU_TEX_KEEP': 'textures the GPU wrote, kept in its cache',
    'DM_MOVIE_ASYNC': 'its movie decoder on a thread', 'DM_MOVIE_EOS_SEPARATE': "the end of a movie, which this app already says after its last picture",
    'DM_MOVIE_EOS_EMPTY': 'the end of a movie, which this app already says after its last picture', 'DM_LAUNCH_PARAMS': "what the collection's first screen would tell the game, its language for one",
    'DM_LAUNCH_PARAMETER': "what the collection's first screen tells the game when it starts it, which that screen does here",
    'DM_LAUNCH_PREOPEN_USER': "the player's account, which the collection's first screen hands over here",
    'DM_TOUCH_DOCKED': 'touch while docked',
    'DM_GL_STRAY_SEMI': 'this app does it by itself, for every OpenGL shader a phone refuses', 'DM_GL_SWAP_INTERVAL': 'the option DM_GL_HALF_RATE keeps 30 fps here',
    'DM_FPS_PIN': 'its frame pacing', 'DM_ADAPTIVE_FPS': 'its frame pacing', 'DM_ANDROID_DEFER_REPORTS': 'when it writes its log',
    'DM_LANG': "the game's language: the player's own choice here",
    'DM_PIN_REPLAY': 'which cores its drawing runs on', 'DM_VK_X_NOPRERESET': 'speed of its command buffers', 'DM_VK_PCACHE_DEFER': 'when it writes its pipeline cache',
}
ANDROID_ROWS = {'pacing': 'its frame pacing', 'data_bundles': 'how it splits the installed files', 'romfs_packs': 'how it splits the installed files'}
EMPTY_LEFT = {'geo_pairs.tsv', 'mesh_pairs.tsv', 'shader_pso_pairs.tsv'}   # tables no tool here reads, left out only when they have no rows
SHOWN = {('0100E9A00CB30000', 'v0'): '1.0.0', ('010016A00AEC0000', 'v524288'): '1.0.13'}   # a version's name from its author's notes, where the build row has a question mark
RENAMED = {'DM_VK_TU_NOLRZFC': 'DM_VK_TU_NO_LRZ_FC'}   # the same switch under this app's name (TU_DEBUG=nolrzfc)
ASPECT = {'ratio_f32', 'width_movz', 'width_u32', 'area_width_u32', 'area_height_u32', 'nop', 'ratio_fmov', 'ratio_movz', 'ratio_movk'}   # the aspect_plan kinds the loader takes (dm/tools/tests/test_aspect_plan.py)
OPTIONS_LEFT = {'DM_VK_TBUF_GW_SB': 'a graphics switch of its own pull request that is not here, so torches and lights may flicker'}
UNTESTED = 'not yet tested in 3decker-NX (sin probar)'
PLAYERS = 'Players report it working in this app; we have not run it on a phone of ours'   # the other honest line of a README: reports counted, no run of ours


def origin(r):   # (repository, licence, folder of the profiles, branch or commit page, pull request or '')
    name, _, pull = r['source'].partition('#')
    repo, licence, root, branch = SOURCES[name.partition('@')[0]]
    return repo, licence, root, branch, pull


def opengl(r): return 'OpenGL' in r['engine'] and 'NVN' not in r['engine']   # the engine column says how a game draws where it is not NVN alone: 'GameMaker, OpenGL ES'; 'CyberConnect2, NVN and OpenGL ES'


def kind(r): return r['source'].partition('#')[0].partition('@')[0]


def bare(r): return kind(r) in ('nxnative', 'nxandroid', 'ibuhs') or any(k == 'shader_map.tsv' for _, k, _ in changes(r['id'], 'left'))   # no shader tables come along


def vulkan(r): return 'guest Vulkan' in r['engine']   # the game brings its own SPIR-V: no tables and no split


def forked(r): return r['source'].partition('@')[2]   # the fork's owner, or ''


def empty(text): return not [l for l in text.splitlines() if l and l[0] != '#' and not l.startswith('package\tindex\t')]   # a table with its header alone


def rows():
    with open(LIST, encoding='utf-8', newline='') as f:
        return {r['id']: r for r in csv.DictReader((l for l in f if not l.startswith('#')), delimiter='\t', quoting=csv.QUOTE_NONE)}


def changes(i, what=None):   # [(what, key, file or row, why)] of one game
    with open(CHANGES, encoding='utf-8', newline='') as f:
        got = [(c['what'], c['row'].replace(' | ', '\t'), c['why']) for c in csv.DictReader((l for l in f if not l.startswith('#')), delimiter='\t', quoting=csv.QUOTE_NONE) if c['id'] == i]
    return [c for c in got if what in (None, c[0])]


def folder(r): return REPO / SIDES[r['switch']][1] / 'games' / r['id']


def git(clone, *a, data=None):
    p = subprocess.run(['git', '-C', str(clone), *a], input=data, capture_output=True)
    if p.returncode: raise SystemExit(f'git {" ".join(a)}: {p.stderr.decode("utf-8", "replace")[-400:]}')
    return p.stdout


def blobs(clone, rev, root):   # {name below root: bytes}, in one read
    entries = [l.split('\t', 1) for l in git(clone, 'ls-tree', '-r', rev, root + '/').decode().splitlines()]
    out, at = {}, 0
    data = git(clone, 'cat-file', '--batch', data=''.join(m.split()[2] + '\n' for m, _ in entries).encode())
    for _, name in entries:
        end = data.index(b'\n', at); size = int(data[at:end].split()[2])
        out[name[len(root) + 1:]] = data[end + 1:end + 1 + size]; at = end + size + 2
    return out


def added(clone, rev, root, i):   # {name below dm/games/<i>: bytes}: the files the patches of root add (kind ibuhs)
    out = {}
    for name, data in blobs(clone, rev, root).items():
        for part in re.split(rb'^diff --git ', data, flags=re.M)[1:] if name.endswith('.patch') else []:
            m = re.search(rb'^--- /dev/null\r?\n\+\+\+ b/dm/games/' + i.encode() + rb'/(\S+)\r?\n', part, re.M)
            if not m: continue
            text = b''.join(l[1:] for l in part[m.end():].splitlines(keepends=True) if l[:1] == b'+')
            if not m[1].startswith(b'shader_map') and (m[1].endswith((b'game.tsv', b'README.md')) or not empty(text.decode('utf-8'))): out[m[1].decode()] = text   # NX 18 makes a header of each table it lacks
    return out


def lf(b): return b.replace(b'\r\n', b'\n')


def value(text, key):
    m = re.search(rf'^{key}\t(.*)$', text, re.M)
    return m[1].strip() if m else None


def builds(text): return [l.split('\t')[1:3] for l in text.splitlines() if l.startswith('build\t')]


def package(text):   # (version, what a player reads of it: '1.0.2', or the version itself where the author had no name for it)
    v = value(text, 'package')
    shown = dict(builds(text)).get(v, '?')
    return v, v if shown in ('?', v) else re.sub(r'^[vV](?=\d)', '', shown)


def left(what, why): return f'# 3DECKER-NX: `{what}` left out: {why}'


def android(text):
    """What nx2android's launcher card sets → (comments for game.tsv, what this tool does not know of it)"""
    out, unknown = [], []
    for l in text.splitlines():
        c = l.split('\t')
        if c[0] in ANDROID_ROWS: out.append(left(' '.join(c), ANDROID_ROWS[c[0]]))
        elif c[0] == 'env':
            for v in re.split(r'\s+(?=[A-Z][A-Z0-9_]*=)', ' '.join(c[1:]).strip()):   # a value may have spaces (nxhost's DM_LAUNCH_PARAMETER)
                why = ANDROID_LEFT.get(v.split('=')[0])
                if why: out.append(left(v, why))
                else: unknown.append(v)
    return out, unknown


def game_tsv(r, text, commit, said=()):
    """The profile as this app takes it. The author's lines stay; what is left out or changed is said in a comment"""
    text = re.sub(r', (?:survey|from) (?:/home/\S+|[A-Z]:\\\S+|\.\.\\\S+|<NSP folder>\S+|PATH_REMOVED)', '', text.replace('packer/', 'dm/gfx/tools/')).replace('\u00e2\u201e\u00a2', '\u2122')   # the author's own folder, and a trade mark sign read in the wrong encoding
    repo, licence = origin(r)[:2]
    lines, unity = text.rstrip('\n').split('\n'), 'Unity' in r['engine']
    head = [f"# 3DECKER-NX: profile of {repo} {commit} ({r['authors']}, {licence}). Not run in this app yet."]
    if bare(r) and not opengl(r) and not vulkan(r): head[0] += " No shader tables: Prepare takes the dump's own (ShaderLibs.adoptSplitTables)."
    alias = (unity or 'Next Level Games' in r['engine']) and kind(r) in ('nxnative', 'nxandroid') and int(value(text, 'sys_resource') or '0', 16) and value(text, 'mem_alias') == '0x118000000' and value(text, 'mem_reserve') == '0x140000000'
    out = []
    wide = {l.split('\t')[2] for l in lines if l.startswith('aspect_plan\t')} - ASPECT   # the rows work together: all or none
    if wide: out.append(left('aspect_plan', "its wide picture is code of another loader: the game keeps the Switch's shape"))
    cut = {row: why for _, row, why in changes(r['id'], 'left')}
    for l in lines:
        for a, b in RENAMED.items(): l = re.sub(rf'\b{a}\b', b, l)
        c = l.split('\t')
        if c[0] in ('build', 'package', 'shader_versions'): c = [x.strip() for x in c]; l = '\t'.join(c)
        if kind(r) == 'quinaport' and c[0] in ('build', 'package', 'shader_versions'):   # its versions are bare numbers: v<number> here
            c[1] = re.sub(r'^(?=\d)', 'v', c[1])
            if c[0] == 'build' and c[2] == '?': c[2] = SHOWN.get((r['id'], c[1]), '?')
            l = '\t'.join(c)
        if c[0] in cut: l = f"# 3DECKER-NX: {c[0]} left out: {cut[c[0]]}"; c = ['']
        if c[0] == 'aspect_plan' and wide: continue
        if c[0] == 'option' and c[1] in OPTIONS_LEFT: l = left(c[1], OPTIONS_LEFT[c[1]])
        if c[0] == 'recommend' and any(f'option.{o}=' in l for o in OPTIONS_LEFT): continue
        if c[0] == 'name' and r.get('name'): l = f"name\t{r['name']}"
        if c[0] in KEYS_LEFT: l = left(' '.join(c), KEYS_LEFT[c[0]])
        if tuple(c[:2]) in PARTIAL: l = left(' '.join(c), "with the author's tables, a part of the game's shaders: Prepare takes the dump's own")
        if c[0] == 'pso_protect_outputs': l = "# 3DECKER-NX: the author's `pso_protect_outputs`: no draw is left out while its pipeline is built (README.md)\nrecommend\tany\tpso_async=off"
        if c[0] == 'glslc_capture_route': l = f'capture_keys\t{c[2]}'   # <seconds> <steps, in the host's DM_KEYS form> <a name for the new save>
        if c[0] == 'game_env':   # the host's switches of another project's graphics layer
            keep = [v for v in c[1].split() if not v.startswith('DM_')]; gone = [v for v in c[1].split() if v.startswith('DM_')]
            if set(v.split('=')[0] for v in gone) - {'DM_VK_CLASSIC_RP', 'DM_VK_RP_BAR_NARROW'}: raise SystemExit(f"{r['id']}: game_env {' '.join(gone)}")
            if gone: out.append(left(' '.join(gone), "speed alone, on its own graphics layer"))
            if keep: l = 'game_env\t' + ' '.join(keep)
            elif gone: continue
        if c[0] == 'guest_vulkan': l = '\t'.join(c[:2])   # the kit names the engine after the main build; pack_android.py takes the build alone
        if c[0] == 'zip_store': l = '\t'.join([c[0], ':'.join(x for x in c[1].split(':') if x != '.metallib')])   # the Mac's shader library
        rule = "Unity's frame limit (unity_fps.py)" if unity else "the Katana Engine's own frame rate setting" if 'Katana' in r['engine'] else None   # what fps_target would need
        if c[0] == 'fps_target' and rule and kind(r) == 'nxnative':
            while out and out[-1].startswith('#') and re.search(r'fps|frame[ -]rate|limit|interval|targetFrameRate|vSync', out[-1], re.I): out.pop()
            l = f"# 3DECKER-NX: fps_target left out: nxnative's rule for {rule} is not in this app"
        if c[0] == 'graphics': l = '# 3DECKER-NX: graphics left out: this app reads it from main'
        if c[0] == 'shader_note' and opengl(r): continue
        if alias and c[0] == 'mem_reserve': out.append("# 3DECKER-NX: 1 GiB more than nxnative's: this app's SDK rules leave regions of 1 GB and more aligned to 1 GB, which cost Neon White its last one"); l = 'mem_reserve\t0x180000000'
        if alias and c[0] == 'mem_alias': l = 'mem_alias\t0x158000000'
        if c[0] == 'recommend':   # each says where its fact is written (test_android_recommend.py)
            above, block = len(out) - 1, []
            while above >= 0 and out[above].startswith('#'): block.append(out[above]); above -= 1
            if not re.search(r'README\.md|peanuts-docs/reference', ' '.join(block)): out.append("# 3DECKER-NX: the author's reason is in README.md")
        out.append(l)
    if opengl(r): out += ['', "# 3DECKER-NX: this row lets a pack have no NVN shaders (pack_android.py no_nvn_shaders)", f"shader_note\t{value(text, 'name')} has no NVN shaders (its GLSL shaders go through the GL layer)"]
    for _, row, why in changes(r['id'], 'added'): out += ['', f'# 3DECKER-NX: {why}', row]
    at = next((i for i, l in enumerate(out) if not l.startswith('#')), 0)
    if r.get('set'):   # in place of the profile's own row of that key
        new = [x.split('=', 1) for x in r['set'].split(';')]
        out = [l for l in out if l.split('\t')[0] not in {k for k, _ in new}] + ["# 3DECKER-NX: from the author's notes"] + [f'{k}\t{v}' for k, v in new]
    return '\n'.join(out[:at] + head + list(said) + out[at:]) + '\n'


def note(r, text, commit):
    """README.md's lines on what this app has: build.gradle and games_list.py read 'not yet tested in 3decker-NX' in it"""
    repo, licence, root, branch, pull = origin(r)
    v, shown = package(text)
    link = f"[{repo}'s open pull request #{pull}](https://github.com/{repo}/pull/{pull})" if pull else f"[{repo}](https://github.com/{repo}/tree/{branch}/{root}/{r['id']})"
    if kind(r) == 'ibuhs': link = f"[{repo}'s patches](https://github.com/{repo}/tree/{commit}/{root})"
    if kind(r) == 'shellkit': link = f"a kit file made with [{repo}](https://github.com/{repo}) from a player's own game"
    if forked(r): link = f"[{forked(r)}'s fork of {repo}](https://github.com/{repo}/tree/{commit}/{root}/{r['id']})"
    if kind(r) in OWN and r['ran'].startswith('none: '):   # a kit its author built and never started: no runs to speak of
        out = [f"> **3decker-NX:** profile from {link} ({commit}, by {r['authors']}; {licence}), {UNTESTED}. **Nobody says they ran the game with it, on any device:** {r['ran'][6:]}."]
    elif kind(r) in APPS:   # an Android app: nothing is known of where a profile of it ran but what its page says
        out = [f"> **3decker-NX:** profile from {link} ({commit}, by {r['authors']}; {licence}), {UNTESTED}. The runs below are its author's: {r['ran']}."]
    elif kind(r) in OWN:
        out = [f"> **3decker-NX:** profile from {link} ({commit}, by {r['authors']}; {licence}), {UNTESTED}. The runs below are its author's{'' if 'Devnuts' in r['ran'] else ', on ' + OWN[kind(r)]}: {r['ran']}."]
    elif r['ran'].startswith('none: '):
        out = [f"> **3decker-NX:** profile from {link} ({commit}, by {r['authors']}; {licence}), {UNTESTED}. **Nobody says they ran the game with it, on any device:** {r['ran'][6:]}."]
    elif r['ran'].startswith(TOO):
        out = [f"> **3decker-NX:** profile from {link} ({commit}, by {r['authors']}; {licence}), {UNTESTED}. The runs below are its author's, on {MAC[kind(r)]}. {r['ran'][len(TOO)].upper() + r['ran'][len(TOO) + 1:]}."]
    else:
        out = [f"> **3decker-NX:** profile from {link} ({commit}, by {r['authors']}; {licence}), {UNTESTED}. **It has never run on Android, in any app:** the runs below are its author's, {r['ran'] if r['ran'].startswith('on ') else 'on ' + MAC[kind(r)] + ': ' + r['ran']}."]
    out.append('>')
    out.append(f"> - Only {'the base game' if v == 'v0' else 'the update'} {shown}{'' if shown == v else f' (`{v}`)'} is accepted{', with no update' if v == 'v0' and r['switch'] == '1' else ''}.")
    if kind(r) == 'shellkit': out[-1] = f"> - These versions are accepted: {', '.join(f'{b} (`{a}`)' for a, b in builds(text))}."
    if 'OpenGL' in r['engine']: out.append("> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.")
    if not opengl(r) and not vulkan(r) and (bare(r) or not (folder(r) / 'shader_map.tsv').is_file() and 'left out: with the author' in text): out.append("> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.")
    if '# 3DECKER-NX: fps_target left out: nxnative' in text: out.append("> - `fps_target` is left out: nxnative's rule for it is not in this app, so the game keeps its own frame rate.")
    if '# 3DECKER-NX: 1 GiB more' in text: out.append('> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.')
    out += [f'> - {m[1][0].upper() + m[1][1:]}.' for m in re.finditer(r'^# 3DECKER-NX: (`[^`]+` left out: .*)$', text, re.M)]
    if value(text, 'glslc_outputs') and not r['en']: out.append(f"> - The game makes shaders when it starts ({value(text, 'glslc_outputs')} programs by the author's count): Prepare starts it once to save them, then finishes.")
    for what, row, why in changes(r['id']): out.append(f"> - `{row.split(chr(9))[0]}` left out: {why}." if what == 'left' else f"> - Added here (`{' '.join(row.split(chr(9))[:2])}`): {why}.")
    if r['en']: out.append(f"> - {r['en']}")
    return '\n'.join(out)


def readme(r, text, tsv, commit):
    def link(m):
        t = m[1]
        if re.match(r'https?:|#', t): return m[0]
        name = re.sub(r'^(\.\./)+(docs|peanuts-docs)/', '', t)
        if name != t:   # the same page here, or the author's
            here = name.split('#')[0]
            if (REPO / 'peanuts-docs' / here).is_file():
                up = '../' * (4 if r['switch'] == '2' else 3)
                anchor = name[len(here) + 1:]
                body = (REPO / 'peanuts-docs' / here).read_text(encoding='utf-8')
                slugs = {re.sub(r'[^\w\- ]', '', h.lower()).strip().replace(' ', '-') for h in re.findall(r'^#+ (.+)$', body, re.M)}
                if not anchor or anchor in slugs: return f'](../../../{"../" if r["switch"] == "2" else ""}peanuts-docs/{name})'.replace('../../../../', up)
        elif t in kept or re.fullmatch(r'\.\./0[0-9A-F]{15}/README\.md(#.*)?', t) and (folder(r).parent / t.split('/')[1]).is_dir(): return m[0]
        repo, _, root, branch, pull = origin(r)
        if pull or forked(r): branch = commit
        return '](' + f'https://github.com/{repo}/blob/{branch}/' + os.path.normpath(f"{root}/{r['id']}/{t}").replace('\\', '/') + ')'
    kept = {'game.tsv', 'smoke.tsv', 'pso_manifest.tsv'}
    text = text.replace('packer/', 'dm/gfx/tools/')
    text = re.sub(r'^<!-- games table row:.*?-->\n', '', text, flags=re.M)
    text = re.sub(r'\]\(([^)\s]+)\)', link, text)
    title, _, rest = text.partition('\n')
    return f"{title}\n\n{note(r, tsv, commit)}\n\n{rest.strip()}\n"


def manifest(text):   # one R row a program: the preparing step takes the program alone of each (recorded_programs.py)
    from recorded_programs import program
    out, seen = [], set()
    for l in text.splitlines():
        if l.startswith('R\t'):
            p = program(bytes.fromhex(l.split('\t')[1]))
            if not p or p in seen: continue
            seen.add(p)
        out.append(l)
    return '\n'.join(out) + '\n'


def files(clone, rev, r):
    import test_profile_sources as sources
    side, tree = SIDES[r['switch']]
    root = f"{origin(r)[2]}/{r['id']}"
    have = added(clone, rev, origin(r)[2], r['id']) if kind(r) == 'ibuhs' else blobs(clone, rev, root)
    if not have: raise SystemExit(f"{r['id']}: not in {rev}")
    if kind(r) in ('peanuts', 'peanuts-dm', 'polar', 'switchu', 'zn51', 'peanuts-mit'): paths = [root]
    elif kind(r) == 'ibuhs': paths = [origin(r)[2]]
    else: paths = [f'{root}/profile', f'{root}/shaders'] if kind(r) in ('kits', 'shellkit') else [f'{root}/game.tsv']
    commit = git(clone, 'log', '-1', '--format=%h', '--abbrev=8', rev, '--', *paths).decode().strip()
    if kind(r) == 'shellkit': commit = have.pop('sha256').decode()[:8]
    new, unknown, said, cut = {}, [], [], {row for _, row, _ in changes(r['id'], 'left')}
    text = next(lf(d).decode('utf-8-sig') for n, d in have.items() if n.rsplit('/', 1)[-1] == 'game.tsv')
    partial = any(tuple(l.split('\t')[:2]) in PARTIAL for l in text.splitlines())
    for name, data in have.items():
        base = name.rsplit('/', 1)[-1]
        if name.startswith('versions/') and partial: continue   # a sample's tables, by version
        if name.startswith('cheats/'): continue
        if base.endswith('.gz'): base, data = base[:-3], gzip.decompress(data)
        if base in cut: print(f"{r['id']}: {base} left out")
        elif base in ('game.tsv', 'README.md') or base in TABLES: new[base] = lf(data).decode('utf-8-sig')
        elif base == 'patches.py' and (folder(r) / 'patches.py').is_file(): print(f"{r['id']}: patches.py: the one here, already read, stays")
        elif base == 'patches.py' and (folder(r) / 'patches.tsv').is_file(): print(f"{r['id']}: patches.py left out, patches.tsv here stands for it")
        elif base == 'android.tsv' and kind(r) in APPS:   # that app's launcher card
            more, bad = android(lf(data).decode('utf-8')); said += more; unknown += bad
        elif FILES_LEFT.get(base): said.append(left(base, FILES_LEFT[base]))
        elif base in FILES_LEFT: pass
        elif base in EMPTY_LEFT and empty(lf(data).decode('utf-8')): pass
        elif base not in LEFT: unknown.append(name)
    if bare(r) and not opengl(r): new = {n: t for n, t in new.items() if n in ('game.tsv', 'README.md', 'pso_manifest.tsv', 'smoke.tsv', 'patches.tsv') or (kind(r) in ('nxnative', 'ibuhs') and 'shader_map.tsv' not in cut)}   # pairs and facts without their map
    if unknown: raise SystemExit(f"{r['id']}: files this tool does not know: {' '.join(unknown)}")
    if 'README.md' not in new: new['README.md'] = f"# {value(new['game.tsv'], 'name')} (`{r['id']}`)\n\nThe profile came with no notes of its own.\n"
    if value(new['game.tsv'], 'guest_vulkan'):   # the game brings its own SPIR-V: the kit's shader tables are headers alone, and Prepare splits nothing
        for n in [n for n in new if n.startswith(('shader_', 'pso_')) and empty(new[n])]: del new[n]
    if opengl(r):   # no NVN shaders: headers alone, which the packer and the phone take with the shader_note row. All of them: the library build opens each (dmsh_build.py)
        for n in [n for n in new if n.startswith(('shader_', 'pso_', 'bf_', 'dual_')) and (empty(new[n]) or n == 'shader_map.tsv.conflicts.tsv')]: del new[n]
        for n in GL_TABLES: new.setdefault(n, (REPO / 'dm/games/0100CD801CE5E000' / n).read_text(encoding='utf-8').replace('Balatro', value(new['game.tsv'], 'name')))
    tsv = new['game.tsv'] = game_tsv(r, new['game.tsv'], commit, said)
    if not opengl(r) and ('shader_map.tsv' not in new or partial):
        if value(tsv, 'shader_groups') is None: tsv = new['game.tsv'] = tsv + 'shader_groups\t/=romfs\n'   # what a profile without tables has at least (peanuts/tests/test_kits_tools.py)
    words = sources.code_words(side) | {k for s, k in sources.NO_USE if s == side}
    keys = {l.split('\t')[0] for l in tsv.splitlines() if l and l[0] not in '# \t'}
    if keys - words: raise SystemExit(f"{r['id']}: no code here reads {' '.join(sorted(keys - words))}")
    made, given = sources.label_kinds(REPO / tree / 'gfx/tools')
    kinds = {m[1].decode() for m in sources.KIND.finditer(new.get('shader_map.tsv', '').encode())}
    if kinds - made - given: raise SystemExit(f"{r['id']}: no reader here writes {' '.join(sorted(kinds - made - given))}")
    if partial:   # checked above: a reader here knows every kind of source the author found
        for n in [n for n in new if n.startswith(('shader_', 'pso_', 'bf_want', 'dual_want', 'geo_mesh'))]: del new[n]
    if 'pso_manifest.tsv' in new:
        if r['switch'] == '2': del new['pso_manifest.tsv']   # the Mac's list: nothing of the Switch 2 side reads it
        elif re.search(r'^R\t', new['pso_manifest.tsv'], re.M): new['pso_manifest.tsv'] = manifest(new['pso_manifest.tsv'])
    for n in new:
        if n not in ('README.md', 'game.tsv'): new[n] = new[n].replace('packer/', 'dm/gfx/tools/', 4)
    new['README.md'] = readme(r, new['README.md'], tsv, commit)
    if r['switch'] == '2':
        new['readiness.tsv'] = ('# What this game needs of an Android phone, for the launcher\'s readiness check (the format in dm/games/README.md "Readiness rows").\n'
                                '# A status row also marks the game as supported on Android: gradle.properties\' nxGames builds every such profile into the APK (dm/tools/tests/test_android_games.py).\n\n'
                                + (f"# In bring-up on Android: imported from {origin(r)[0].split('/')[1]}'s profile" if kind(r) in OWN else "# In bring-up on Android: imported from nxnative's Mac profile, no shader tables: Prepare makes them from the dump")
                                + '; not yet run on 3decker-NX (the note)\nstatus\tbring-up\n')
    d = folder(r); d.mkdir(parents=True, exist_ok=True)
    for n, t in new.items(): (d / n).write_bytes(t.encode('utf-8'))
    print(f"{r['id']} {value(tsv, 'name')} {' '.join(package(tsv))} {commit}: {len(new)} files, {sum(len(t) for t in new.values())} characters")


def edit(path, f):
    p = REPO / path; old = p.read_bytes().decode('utf-8'); new = f(old)
    if new != old: p.write_bytes(new.encode('utf-8')); print('changed', path)


def commit_of(tsv): return re.search(r'^# 3DECKER-NX: profile of \S+ ([0-9a-f]{7,10}) ', tsv, re.M)[1]


def slug(s): return re.sub(r'[^a-z0-9]+', '-', s.lower().replace("'", '')).strip('-')


def add_id(text, i): return text if i in text else text.rstrip('\n') + '\n' + i + '\n'


def add_games(text, i):
    m = re.search(r'^nxGames=(.*)$', text, re.M)
    return text if i in m[1].split(',') else text[:m.end()].rstrip() + ',' + i + text[m.end():]


def table_row(text, i, row, start, prefix='| ['):   # after the last row of the table that begins at start
    if f'`{i}`' in text[text.index(start):]: return text
    lines, at = text.split('\n'), None
    first = text[:text.index(start)].count('\n')
    for n in range(first, len(lines)):
        if lines[n].startswith(prefix): at = n
        elif at is not None and not lines[n].startswith('|'): break
    return '\n'.join(lines[:at + 1] + [row] + lines[at + 1:])


def lists(which):
    for r in which:
        tsv = (folder(r) / 'game.tsv').read_text(encoding='utf-8')
        i, name, (v, shown), commit = r['id'], value(tsv, 'name'), package(tsv), commit_of(tsv)
        repo, licence = origin(r)[:2]
        base, what = v == 'v0', shown + ('' if shown == v else f' ({v})')
        if r['switch'] == '1':
            edit('peanuts/release-titles.txt', lambda t: add_id(t, i))
            edit('android/app/gradle.properties', lambda t: add_games(t, i))
            notes = REPO / f'peanuts/kits/games/{i}.tsv'
            if not notes.exists(): notes.write_bytes(f"# kit notes\tformat 1\nversion\t1.0.0\t{r['date']}\t0.2.2.1\nnew\tBuilds version {shown}.\n".encode())
            edit('dm/games/README.md', lambda t: table_row(t, i, f"| [{name}]({i}/README.md) | `{i}` | {shown} | {r['sdk']} | {r['engine']}; profile from {repo.split('/')[1]}, untested here | {'OpenGL ES' if opengl(r) else 'Vulkan' if 'guest Vulkan' in r['engine'] else 'NVN'} |", '| Game | Title ID'))
        else:
            edit('s2/android/app/gradle.properties', lambda t: add_games(t, i))
            edit('s2/dm/games/README.md', lambda t: table_row(t, i, f"| [{name}]({i}/README.md) | `{i}` | {shown} (Switch 2; from {repo.split('/')[1]}, untested here) | {r['sdk']} (Ounce) | {r['engine']} | NVN2 |", '| Game | Title ID'))
        never = ' and never run on Android' if kind(r) in MAC and not r['ran'].startswith(TOO) else ''
        status = f"Profile from [{repo}](https://github.com/{repo}) ({commit}, by {r['authors']}; {licence}), not tested yet in this app{never}; {'base version' if base else 'update'} {what}"
        if r['en']: status += '. ' + r['en'].rstrip('.')
        anchor = ('<a id="games-183-nx"></a>' if kind(r) == 'nxnative' else '<a id="games-183"></a>') if r['switch'] == '1' else '<a id="games-183-s2"></a>'
        edit('README.md', lambda t: table_row(t, i, f'| {name} | `{i}` | {status} |', anchor, '|'))
        with_ = {'es': f'con la versión base {shown}, sin actualizaciones' if base else f'con la actualización {shown}',
                 'pt': f'com a versão base {shown}, sem atualizações' if base else f'com a atualização {shown}',
                 'en': f'with the base version {shown}, no updates' if base else f'with update {shown}'}
        said = {'es': 'Ya se puede preparar desde la app, {}. Todavía no lo hemos probado en un teléfono: cuéntanos cómo va con «Reportar este juego».',
                'pt': 'Já pode ser preparado pelo app, {}. Ainda não o testamos em um celular: conte como foi em «Reportar este jogo».',
                'en': 'It can now be prepared in the app, {}. We have not tested it on a phone yet: tell us how it goes with «Report this game».'}
        body = [f'games\t{i}', 'area\tconsolas', 'kind\tnuevo', 'status\ten prueba', 'tier\ttodas'] if r['switch'] == '2' else [f'games\t{i}', 'kind\tnuevo', 'status\ten prueba', 'tier\ttodas']
        if r['reports']: body.append(f"reports\t{r['reports']}")
        body += [f"{l}\t{said[l].format(with_[l])}{' ' + r[l] if r[l] else ''}" for l in ('es', 'pt', 'en')] + [f'source\t{repo} {commit} ({licence})']
        same = [x for x in rows() if x < i and (REPO / SIDES[r['switch']][1] / 'games' / x / 'game.tsv').is_file() and value((folder(rows()[x]) / 'game.tsv').read_text(encoding='utf-8'), 'name') == name]
        (REPO / 'changes/next').mkdir(exist_ok=True)   # two releases of a game with one name: the ID tells their files apart
        (REPO / f"changes/next/perfil-{slug(name)}{'-' + i.lower() if same else ''}{'-ns2' if r['switch'] == '2' else ''}.tsv").write_bytes(('\n'.join(body) + '\n').encode('utf-8'))
    ones = [r['id'] for r in which if r['switch'] == '1']
    if ones: frame_rates(ones)


def frame_rates(ids):   # the pinned frame rate caps, by the test's own harness
    sys.path.insert(0, str(REPO / 'dm/tools/tests'))
    import test_android_frame_rate_games as t
    new = [i for i in ids if i not in t.EXPECTED]
    if not new: return
    got = t.run_harness(new)
    text = ''.join(f"    {i!r}: ({', '.join(repr(x) for x in (value((REPO / 'dm/games' / i / 'game.tsv').read_text(encoding='utf-8'), 'name'),) + got[i])}),\n" for i in new)
    edit('dm/tools/tests/test_android_frame_rate_games.py', lambda s: re.sub(r'(^EXPECTED = \{\n.*?)(^\})', lambda m: m[1] + text + m[2], s, count=1, flags=re.M | re.S))


def problems():
    text = {p: (REPO / p).read_text(encoding='utf-8') for p in ('peanuts/release-titles.txt', 'android/app/gradle.properties', 's2/android/app/gradle.properties', 'dm/games/README.md',
                                                                's2/dm/games/README.md', 'README.md', 'NOTICE')}
    out = []
    for i, r in rows().items():
        d = folder(r)
        if not (d / 'game.tsv').is_file(): out.append(f'{i}: no profile'); continue
        said = (d / 'README.md').read_text(encoding='utf-8')
        if UNTESTED not in said and PLAYERS not in said and not r['tested']: out.append(f'{i}: README.md does not say it is not tested (a phone run goes in the tested column)')
        for p in ['README.md', 'NOTICE'] + (['peanuts/release-titles.txt', 'android/app/gradle.properties', 'dm/games/README.md'] if r['switch'] == '1' else ['s2/android/app/gradle.properties', 's2/dm/games/README.md']):
            if i not in text[p]: out.append(f'{i}: not in {p}')
    return out


def main(a):
    all_ = rows()
    if a[:1] == ['files'] and len(a) > 3:
        for i in a[3:]: files(a[1], a[2], all_[i])
    elif a[:1] == ['lists']: lists([all_[i] for i in a[1:]] if a[1:] else [r for r in all_.values() if (folder(r) / 'game.tsv').is_file()])
    elif a == ['check']:
        bad = problems(); print('\n'.join(bad) or f'{len(all_)} imported profiles on their lists'); return bool(bad)
    else: raise SystemExit(__doc__)


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
