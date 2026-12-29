#!/usr/bin/env python3
"""Writes the GitHub issue forms (.github/ISSUE_TEMPLATE/<n>_*.yml) from one source, so the fields the forms share stay alike.

    python3 peanuts/scripts/issue_forms.py          # write the forms
    python3 peanuts/scripts/issue_forms.py --check  # exit 1 if a form differs from what this script writes

The forms are 3decker-NX's (github.com/3decker/3decker-NX). The games and their versions are the game catalog's
(peanuts/scripts/games_catalog.py: the shipped Switch 1 games, each version Android plays); the app versions are the headings of the in-app
changelog (android/app/src/main/assets/3decker-nx/changelog-versions.md, newest first, unreleased ones skipped). Run this script again after
a release or a game is added.
The fields come from what the issues so far had to ask for again and again (the log of the run, the driver really used, the settings,
a rebuild after an update, where the game and the build are, an older version that worked). Every form keeps free text boxes for more.
"""
from pathlib import Path
import importlib.util
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
FORMS = ROOT / '.github/ISSUE_TEMPLATE'
APP = '3decker-NX'
REPO = 'https://github.com/3decker/3decker-NX'
IDEAS = f'{REPO}/discussions/categories/ideas'
CHANGELOG = 'android/app/src/main/assets/3decker-nx/changelog-versions.md'
OTHER_VERSION = 'One of these games, but another update or the base game (say which below)'
ANOTHER_GAME = 'Another game the app supports, or a Switch 2 game (say which below; not for requests)'
# game requests are not taken as issues: every form says so first; a wish for a game goes to the Discussions (Ideas)
NO_REQUESTS = ('**Requests for new games are not accepted as issues.** Issues are for problems with the games and versions the app already '
               f'supports (the [Supported games]({REPO}#supported-games) list). An issue asking for a game, another version or DLC is closed: '
               f'post a game wish in [Discussions › Ideas]({IDEAS}) instead.\n')

_spec = importlib.util.spec_from_file_location('games_catalog', Path(__file__).with_name('games_catalog.py'))
catalog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(catalog)


# ---- Inputs ----

def game_versions(root=ROOT):
    """One option per game and version this app plays, in name order, the newest version first. Builds of one game that show the same version
    (byte-identical updates, such as two update numbers of one display version) are one option: a player could not tell two of them apart (#1380)"""
    out = []
    for g in catalog.build(root, warn=lambda m: None)['games']:
        for b in g['builds']:
            shown = b['display'] or f'update v{b["number"]}'
            out.append(f'{g["name"]} {shown} ({g["title_id"]})')
    return list(dict.fromkeys(out))


HEADING = re.compile(r'^##\s+(\d+(?:\.\d+)+)\b(.*)$')
TEST_BUILD = 'A test or development build (say which in "Anything else")'


def released(root=ROOT):
    """The released app versions, newest first: the changelog's "## X.Y.Z (date)" headings, without one marked "(sin publicar)" (unreleased)"""
    out = []
    for ln in (root / CHANGELOG).read_text(encoding='utf-8').splitlines():
        m = HEADING.match(ln.strip())
        if m and 'sin publicar' not in m.group(2).casefold():
            out.append(m.group(1))
    out = list(dict.fromkeys(out))
    if not out:
        raise SystemExit(f'issue forms: no version heading in {CHANGELOG}')
    return out


def current(root=ROOT):
    """The newest release"""
    return released(root)[0]


def versions(root=ROOT):
    """The release options: the newest and the two before it, then "<the next one> or older", then test builds"""
    v = released(root)
    out = [f'{v[0]} (the newest)'] + v[1:3]
    if len(v) > 3:
        out.append(f'{v[3]} or older')
    out.append(TEST_BUILD)
    return out


# ---- Elements ----

def md(text):
    return {'type': 'markdown', 'attributes': {'value': text}}


def field(kind, id_, label, description=None, placeholder=None, value=None, options=None, multiple=False, required=False):
    a = {'label': label}
    if description: a['description'] = description
    if multiple: a['multiple'] = True
    if options is not None: a['options'] = options
    if placeholder: a['placeholder'] = placeholder
    if value: a['value'] = value
    e = {'type': kind, 'id': id_, 'attributes': a}
    if required: e['validations'] = {'required': True}
    return e


def text(id_, label, description=None, placeholder=None, value=None, required=False):
    return field('textarea', id_, label, description, placeholder, value, required=required)


def line(id_, label, description=None, placeholder=None, required=False):
    return field('input', id_, label, description, placeholder, required=required)


def save_zip(label, why):
    """The optional save field (Game problem, Setup or app problem): the app's Back up saves, or the backup folder with its manifest zipped"""
    return text('save', label, why + (
        "Hold the game's cover › **Saves** › **Back up saves**. If it makes a `.zip`, drag that file into this box. Otherwise zip the newest "
        "folder in `Switch2/save-backups/<title ID>/` together with the `.manifest.tsv` beside it (then **Import save** checks every file), "
        "and drag the zip in. GitHub takes files up to 25 MB.\n"
        "A save holds your progress, not game data, so it is fine to attach; it can hold the names you gave in the game.\n"),
        'Drag the save .zip here')


def pick(id_, label, options, description=None, multiple=False, required=True):
    return field('dropdown', id_, label, description, options=options, multiple=multiple, required=required)


def checks(id_, label, options, description=None):
    """options: [(text, required)]"""
    return {'type': 'checkboxes', 'id': id_, 'attributes': {'label': label, **({'description': description} if description else {}),
                                                              'options': [{'label': t, **({'required': True} if r else {})} for t, r in options]}}


# 3DECKER begin: the box "Report this game" fills (GitHub fills a form's text boxes from the link, not its dropdowns), and the picks it makes optional
APP_DETAILS = field('textarea', 'app_details', 'Filled by the app',
                    "**Report this game** (the game's page in the app › More) writes the game, the app, your device, driver and settings here: leave "
                    "it as it is, and skip the device and driver picks below. Reporting without the app? Leave this empty and pick them below.")
FROM_APP = 'Filled by the app above? Leave this empty. '


def from_app(*fields):
    """The fields, not required, their description saying the box above has them when the app filled it"""
    out = []
    for f in fields:
        f = {**f, 'attributes': dict(f['attributes'])}
        f.pop('validations', None)
        f['attributes']['description'] = (FROM_APP + f['attributes'].get('description', '')).strip()
        out.append(f)
    return out
# 3DECKER end


LANGUAGE = 'Write in English if you can; another language is fine too.'
NO_FILES = 'Never attach game files, keys, firmware or anything extracted from a game. Logs, saves and screenshots are fine.'
# a report from the app comes first: it is cleaned and has the device, the driver and the log; a log posted here is public
APP_FIRST = ('**Quickest, with no GitHub account:** report it from the app. Hold the game\'s cover › **Report this game** (under **More**): the app takes '
             'private data out and adds your device, the driver and the log. ')
ASK_FIRST = '**Quickest, with no GitHub account:** Settings › Help › **Ask the developer** in the app. The answer comes back in the app. '
LOG_PRIVATE = ('Everything here is public. From 2.0.6 on, **Share log** takes out folder paths, file names, player names and network addresses. '
               '**Older versions share the log as it is**: update the app first, your logs stay. Look through the log before you post it.')
LOG_RAW = ('**This log is not cleaned.** It has folder paths, which can have your Windows user name, and file names. Everything here is public: look '
           'through it and take those out before you post it.')


def rules(play='I play a dump of a game I own, made with my own console.'):
    return checks('rules', 'Rules', [(play, True), ('I am not attaching, offering or linking game files, keys or firmware.', True)],
                  'Posts that share, offer or ask for game files, keys or links are edited or removed.')


def what(description):
    return text('what', 'What happened', description, required=True)


OFTEN = pick('often', 'How often', ['Every time', 'Sometimes', 'Once so far'])

REGRESSION = pick('regression', 'Did it work before?', [
    'It never worked, or this is the first try',
    'It worked in an older app version (say which in "Anything else")',
    'It worked before a game update',
    'It worked before I changed a setting, the driver or a mod',
    "I don't know",
])


def example_game(root=ROOT):
    """The example in the free text box: the catalog's first game (name order) with a display version, as (name, title ID, version, update
    number), so the forms name a game the app plays without this script naming one"""
    for g in catalog.build(root, warn=lambda m: None)['games']:
        for b in g['builds']:
            if b['display']:
                return g['name'], g['title_id'], b['display'], b['number']
    raise SystemExit('issue forms: no game in the catalog has a display version')


def game_fields(which):
    """The game and its version as one pick (a form cannot make one list depend on another), and a line for one that is not listed"""
    name, title, shown, number = example_game()
    return [
        pick('game', 'Game and version', game_versions() + [OTHER_VERSION, ANOTHER_GAME],
             f'Every game with every update this app version plays: pick {which}, as its card shows it. Not listed? Pick one of the last '
             'two lines and write it below.'),
        line('game_other', 'Game and version, if not in the list', 'The name, the title ID (16 characters, on the game\'s sheet) and the '
             f'update, in either form ({shown} or v{number}).', f'{name}, {title}, {shown}'),
    ]


def release():
    return pick('release', f'{APP} version', versions(),
                'Settings › About shows it. In an older version, please try the newest first: many problems are fixed there.')


APK = pick('apk', 'Which APK', [
    '3decker-nx (standard)',
    '3decker-nx-legacy (Android 10–12)',
    '3decker-nx-mali (Mali GPU)',
], 'The APK you installed: its file name says which one.')

CONSOLE = pick('console', 'Switch 1 or Switch 2 game', [
    'Switch 1',
    'Switch 2 (the Switch 2 button)',
], 'Switch 2 games are opened with the app\'s Switch 2 button. A Switch 2 game is not in the game list below: pick its last line and '
   'write the game there.')

DEVICE = [
    pick('device', 'Device', [
        'Phone',
        'Samsung Galaxy Z Fold or Z Flip',
        'Another foldable phone',
        'Tablet',
        'AYN Thor or Odin',
        'Retroid Pocket (any model, with or without a second screen)',
        'AYANEO Pocket',
        'Another handheld',
    ]),
    line('model', 'Model', 'The exact model, as the device\'s settings show it under About phone.', 'Samsung Galaxy Z Fold 6',
         required=True),
    pick('chip', 'Chip', [
        'Snapdragon 8 Elite Gen 5 (Adreno 840)',
        'Snapdragon 8 Elite (Adreno 830)',
        'Snapdragon 8s Gen 4 (Adreno 825)',
        'Snapdragon 8 Gen 3 (Adreno 750)',
        'Snapdragon 8s Gen 3 (Adreno 735)',
        'Snapdragon 8 Gen 2 (Adreno 740)',
        'Snapdragon 8 Gen 1 or 8+ Gen 1 (Adreno 730)',
        'Snapdragon 888, 870 or 865 (Adreno 660 or 650)',
        'Snapdragon 7 series (for example 7+ Gen 2 or 7+ Gen 3)',
        'Snapdragon G series (G3x Gen 2, G3 Gen 3, ...)',
        'Qualcomm Dragonwing (as in the Retroid Pocket Duo)',
        'Snapdragon 6 or 4 series, or older',
        'MediaTek Dimensity or Helio (Mali GPU)',
        'Samsung Exynos (Xclipse or Mali GPU)',
        'Google Tensor',
        "Another chip, or I don't know",
    ], 'The device\'s settings show it under About phone, or look the model up. The chip, not the GPU alone.'),
    pick('ram', 'RAM', ['Less than 8 GB', '8 GB (Android may show 7.x GB)', '12 GB', '16 GB', '24 GB or more']),
    pick('android', 'Android version', ['Android 10', 'Android 11', 'Android 12 or 12L', 'Android 13', 'Android 14', 'Android 15', 'Android 16',
                                        'Android 17', 'Newer than Android 17', 'Older than Android 10']),
]

DRIVER = [
    pick('driver', 'GPU driver (Settings › GPU driver, or the game\'s own)', [
        'System driver',
        'Turnip by Mr. Purple (T-numbers, for example T30)',
        'Turnip Gen8 by StevenMXZ (V-numbers, for example V39)',
        'Another Turnip (mainline Mesa, TurnipZ, Turnip Duo, ...)',
        'PanVK (Mali)',
        'RADV (Xclipse)',
        'Another custom driver',
        "I don't know",
    ], 'The one the game used: a game can have its own. Its log says which driver it really loaded.'),
    line('driver_version', 'Driver name and version, if not the system driver', 'As Settings › GPU driver lists it.', 'Turnip Gen8 V39'),
]

READINESS = pick('readiness', 'Readiness check (Settings › Readiness check)', ['Ready', 'Ready, with limits', 'Not ready', 'Not run'],
                 'Its **Copy report** copies the full text: paste it into "Anything else" when it says more than Ready.')

STORAGE = ['Internal storage', 'microSD card', 'USB drive or SSD', "I don't know"]

LOG_BLOCK = '<details>\n<summary>Log (click to expand)</summary>\n\n```text\npaste the log here, or delete this block when you attach the file\n```\n\n</details>\n'

BUILD_LOG_HOW = ("Tap **Share log** on the game's card on Home (it shows while a build has stopped or failed), on the Prepare card, or hold the "
                 "game's cover › **Help** › **Share log…**, and pick **Newest build** when it asks; then **Save to a folder**, and drag that .zip "
                 "into this box. " + LOG_PRIVATE)


def searched(extra=()):
    return checks('checks', 'Before sending', [('I searched the open issues, and this is not one of them.', False)] + list(extra))


def anything(description):
    return text('extra', 'Anything else', description)


# ---- The forms ----

def game_problem():
    return {
        'name': 'Game problem',
        'description': 'A game crashes, freezes, shows a black screen, draws wrong, runs slowly, sounds wrong, or its controls or saves misbehave',
        'labels': ['bug'],
        'body': [
            md(APP_FIRST + 'Or fill in this form.\n'
               'Thanks for the report. Your device is probably not the one this was tested on, so these details are what a problem is traced '
               'with. Most fields are a pick from a list.\n'
               '**Adding a game went wrong** (the import, Prepare or the companion)? Use **Build problem**. **Keys, firmware, the library, '
               'storage, a driver or companion install, saves import** or the app itself? Use **Setup or app problem**.\n'
               f'{NO_FILES} {LANGUAGE}\n'),
            what('What you did and what you saw, and where in the game (a level, a menu, a scene, a race). Text on the screen is worth '
                 'copying in, word for word.'),
            pick('kind', 'What goes wrong', [
                'The game closes or crashes',
                'The game freezes (the picture stops; say whether sound goes on)',
                'Black or blank screen',
                'Objects, characters, water or sky are black, missing or invisible',
                'Flicker, glow, particles or effects look wrong',
                'Text, menus or videos look wrong',
                'It runs slowly, stutters or the frame rate drops',
                'The game runs too fast or too slow (its speed, not the frame rate)',
                'The device gets hot, or the app says it is too hot',
                'Sound (crackling, missing, out of sync)',
                'Controls, gyro or touch',
                'Saves (not saved, lost, or will not load)',
                'The companion on the second screen',
                'Something else (say what in "What happened")',
            ], multiple=True, description='Pick all that apply.'),
            pick('when', 'When', [
                'When the game starts, before its title screen',
                'In the game\'s menus',
                'While playing',
                'After playing for a while (minutes or hours)',
                'After coming back to the game (from Home, or closing and opening the lid)',
                'Other (say when in "What happened")',
            ]),
            OFTEN,
            REGRESSION,
            APP_DETAILS,   # 3DECKER
            *from_app(CONSOLE, *game_fields('the one the game runs with'), release(), APK, *DEVICE, *DRIVER),   # 3DECKER: optional when the app filled the box
            pick('driver_tried', 'With another driver', [
                'The same problem with another driver',
                'Only with this driver',
                'Not tried',
            ]),
            READINESS,
            pick('settings', 'Settings you changed for this game', [
                'Nothing, all as they came',
                'Console mode (docked or handheld)',
                'Resolution, its scale, or Dynamic resolution',
                'Upscaler or FSR sharpness',
                'Frame rate cap (not "Game owned")',
                'Hold 60 fps',
                'Frame generation',
                'Processor cores',
                'RAM saver',
                'Advanced switches, Tester settings or extra environment',
                'Swap screens',
                'Mods (say which in "Anything else")',
            ], 'Pick all that apply, and give the values in "Anything else".', multiple=True, required=False),
            pick('controls', 'Controls used, if the problem is with controls', [
                'The device\'s own buttons',
                'A Bluetooth controller (Switch Pro, Xbox, DualSense, ...)',
                'A USB controller',
                'On-screen controls',
                'The device\'s gyro',
                'A controller\'s gyro',
            ], multiple=True, required=False),
            text('log', 'Log of the run', (
                "Right after the problem, before you start the game again: hold the game's cover › **Help** › **Share log…** and pick "
                "**Newest game run** when it asks, or Settings › Help › **Share log**. After \"The game stopped unexpectedly\", the dialog's **Share log** works too. Its "
                "file name starts with the game's title ID.\n"
                "Best: save the file, zip it and drag the .zip into this box. Or paste the whole log into the block below (it is collapsed in "
                "the issue), and keep the `<details>` lines.\n" + LOG_PRIVATE + '\n'), value=LOG_BLOCK, required=True),
            text('build_log', 'Build log, if the problem began after a build',
                 'When the game ran before and the problem began after it was built, prepared or updated again. ' + BUILD_LOG_HOW,
                 'Drag the build log .zip here'),
            save_zip('Save zip, to reproduce it', (
                "With your save, the problem can be played on another device instead of guessed at: most of all when it happens at a certain "
                "place or point in the game (for a crash before the title screen it is not needed). Back up right where the problem starts.\n")),
            line('save_from', 'From the save to the problem',
                 'Which slot or file to load and what to do from there. Say so if the save comes from another game version than the one '
                 'picked above, a console or an emulator.', 'Slot 2: walk north out of the village; it freezes on the bridge'),
            anything('The values of the settings you changed, the readiness report, a phone cooler or charger, other apps open, screenshots '
                     'or a short video (a link to YouTube or similar is fine).'),
            searched([
                ("The log is from the run with the problem, of this game (its file name starts with the game's title ID).", True),
                ("I built the game again after the last app update (its page › Build › Rebuild), or it was built with this version.",
                 False),
            ]),
            rules(),
        ],
    }


def build_problem():
    return {
        'name': 'Build problem',
        'description': 'Adding a game went wrong: the import, Prepare or the companion failed, stopped or never finished, or the app closed during it',
        'labels': ['bug'],
        'body': [
            md(APP_FIRST + 'Or fill in this form.\n'
               'Thanks for the report. A build is traced with its **build log**, so that field matters most. Most other fields are a pick '
               'from a list.\n'
               '**The game was built and then misbehaves** when you play? Use **Game problem**. **The game is not listed, has no Build '
               'button, or says Wrong version, File gone or Not Supported Yet**? Use **Setup or app problem**.\n'
               f'{NO_FILES} The build log holds none of them. {LANGUAGE}\n'),
            what('What you did and what you saw.'),
            line('message', 'The message on the card', 'Word for word, as the game\'s card or the Prepare card shows it.',
                 'Finding the shaders stopped'),
            pick('stage', 'Where it stopped', [
                'Importing (reading the NSP, XCI or dump folder)',
                'Converting the game\'s code',
                'Finding or translating the shaders',
                'Companion (downloading or installing it)',
                'It finished, but the card still asks to build or prepare',
                "I don't know",
            ], 'The step the card showed last, with its percentage in "What happened" if it had one.'),
            pick('outcome', 'What the build did', [
                'It failed with a message',
                'It stopped or paused, and Resume does not get further',
                'The progress stands still for a long time',
                'The app closed during it',
                'The device restarted, or got very hot',
                'Something else (say what in "What happened")',
            ]),
            OFTEN,
            REGRESSION,
            CONSOLE,
            *game_fields('the one you built (another update means Build anyway)'),
            pick('source', 'What you built it from', [
                'An NSP',
                'An XCI',
                'A dump folder (exefs and romfs)',
                'A .nup package',
                'Something else (say what in "What happened")',
            ]),
            pick('mods', 'Mods', ['No mods', 'With mods (say which and their version in "What happened")']),
            pick('game_storage', 'Where the game files are', STORAGE),
            pick('build_storage', 'Where the build goes (Settings › Library › Build folder)', STORAGE),
            line('free', 'Free space before the build', 'Roughly, on the storage the build went to. The build log\'s summary has it too.',
                 '40 GB'),
            pick('other_apps', 'Other apps during the build', [
                f'None, only {APP}',
                'Some apps in the background',
                'Another game or an emulator',
                'I used the device for something else meanwhile',
            ]),
            release(),
            APK,
            *DEVICE,
            READINESS,
            text('build_log', 'Build log', BUILD_LOG_HOW + (
                '\nIt holds the build\'s own log, its step logs, the job\'s state and a summary (the app, the device, memory, free space, and '
                'why Android ended the app if it did). Never keys, game files, `.nup` files or saves. If you tried again since, that is fine: '
                'the log keeps the recent tries one after the other.\n'), 'Drag the build log .zip here', required=True),
            anything('The readiness report, what you tried (Resume, Retry, Rebuild, a restart), whether another game builds, a screenshot of the '
                     'card.'),
            searched([("The build log is of this game (its file name has the game's title ID).", True)]),
            rules('I build from a dump of a game I own, made with my own console.'),
        ],
    }


def setup_problem():
    return {
        'name': 'Setup or app problem',
        'description': 'Keys, firmware, the game folder and library, storage, a GPU driver, a companion or mod install, saves, the second screen, '
                       'or the app itself',
        'labels': ['bug', 'app'],
        'body': [
            md(ASK_FIRST + 'Or fill in this form.\n'
               'Thanks for the report. For a game that misbehaves while you play, use **Game problem**; for a build that fails, '
               '**Build problem**.\n'
               f'{NO_FILES} {LANGUAGE}\n'),
            pick('area', 'What it is about', [
                'Keys (prod.keys)',
                'Firmware',
                'The game folder or the library (a game is missing, has no cover, or its base, update or DLC is the wrong one)',
                'A cover says Wrong version, File gone or Not Supported Yet',
                'Storage (microSD, a USB drive, the build folder, file access)',
                'Installing or picking a GPU driver',
                'Installing or updating a companion',
                'Installing a mod',
                'Saves (Back up saves, Restore saves, Import save, or a save from an emulator)',
                'The second screen (which display shows what, Swap screens, an add-on screen)',
                'A warning that the device is too hot',
                'The app itself (it closes, a setting does not stick, the overlay, an app update)',
                'Something else',
            ]),
            what('What you did, step by step, and what you saw.'),
            line('message', 'The message the app shows', 'Word for word, for example the text on the Keys or Firmware row.',
                 'The importer does not accept these keys'),
            OFTEN,
            REGRESSION,
            line('firmware', 'Firmware version, for keys and firmware problems', 'As the Firmware row shows it.', '22.5.0'),
            pick('same_console', 'Keys and firmware, for keys and firmware problems', [
                'Both from my console, dumped at the same system version',
                'Both from my console, dumped at different times',
                "I don't know",
            ], 'Keys and firmware have to match: firmware newer than the keys cannot be read.', required=False),
            pick('storage', 'Storage involved', STORAGE, 'Pick all that apply.', multiple=True, required=False),
            line('game', 'Game, if one is involved', 'Its name, title ID and version, as its card or sheet shows them.',
                 'Super Mario Odyssey, 0100000000010000, 1.4.1'),
            release(),
            APK,
            *DEVICE,
            *DRIVER,
            READINESS,
            text('log', 'Log or screenshots', (
                "Settings › Help › **Share log**, or a screenshot of the screen with the message. For storage problems, the folder's path as the app "
                "shows it. For the library, the folder tree as text (names only, never the files).\n" + LOG_PRIVATE + ' A screenshot can show a path too.\n'), 'Drag the log or screenshots here'),
            save_zip('Save zip, for a save problem', (
                "When a save does not back up, restore, import or load: the save it is about, so the same steps can be tried with it. A save "
                "from a console or an emulator: zip it as you tried to import it, and say where it came from in \"What happened\".\n")),
            anything('The readiness report, what you tried, anything that differs from a usual setup (a launcher, a custom ROM, a file '
                     'manager).'),
            searched(),
            rules(),
        ],
    }


def builder_problem():
    return {
        'name': 'PC prepare tool problem',
        'description': 'Preparing a game on a Windows PC with tools/pc-prep (prep.ps1) fails, or the phone does not take the pack it made',
        'labels': ['bug'],
        'body': [
            md('Preparing the game on the phone? Use **Build problem**. The PC prepare tool is described in '
               f'[tools/pc-prep/README.md]({REPO}/blob/main/tools/pc-prep/README.md).\n'
               'Give paths only as far as they matter, and never attach game files, keys, packs or anything the tool extracted from a game. '
               f'{LANGUAGE}\n'),
            what('What you ran and what happened. Did the pack get made? Did the phone take it (with -Push or Import pack)?'),
            pick('os', 'Windows version', ['Windows 11', 'Windows 10', 'Something else (say which in "What happened")']),
            line('command', 'prep.ps1 command line', 'The command line as you ran it, with every option (-Game, -Apk or -FromPhone, -Push, '
                 '-PushOnly, -CodeOnly, -Root, -DryRun).',
                 'powershell -ExecutionPolicy Bypass -File .\\prep.ps1 -Game "E:\\Games\\Game.nup" -Apk "E:\\Downloads\\3decker-nx.apk" -Push',
                 required=True),
            pick('apk_source', 'Where the tools came from', [
                '-Apk (an APK file on the PC)',
                '-FromPhone (the APK installed on the phone, over adb)',
            ]),
            line('apk_version', 'App version of that APK, and of the phone', 'Both must be the same version.', f'{current()} and {current()}'),
            APK,
            pick('stage', 'Where it stopped', [
                'Reading the APK or setting up its tools',
                'Building the shader translator (.NET)',
                'Reading the game (title, .nup or dump folder)',
                'Rewriting the game\'s code',
                'Splitting or translating the shaders',
                'Checking the finished pack',
                'Copying the pack to the phone (-Push or -PushOnly)',
                'The pack was made, but the phone does not take it',
                "I don't know",
            ]),
            CONSOLE,
            line('game', 'Game', 'Its name, title ID and version, and whether it is a .nup or a dump folder.',
                 'Super Mario Odyssey, 0100000000010000, 1.4.1, .nup', required=True),
            line('tools', 'Python and .NET versions', 'python --version and dotnet --version, and SPIRV-Tools if the failing step uses it.',
                 'Python 3.14.0, .NET 10.0.100', required=True),
            text('output', 'The log', 'Each run writes a log to `<drive>\\3decker-pc\\logs\\` on the game\'s drive (or under -Root). Drag the '
                 'log of the failing run into this box, or paste it, or the whole console output from its start, into the block below. ' + LOG_RAW,
                 value=LOG_BLOCK, required=True),
            anything('What you tried, free space on the drive, anything that differs from the README\'s setup.'),
            searched(),
            checks('rules', 'Rules', [('I am not attaching, offering or linking game files, keys, firmware, packs or anything extracted from a game.',
                                       True)]),
        ],
    }


def feature_request():
    return {
        'name': 'Feature request',
        'description': 'Suggest something the app could do: performance, picture, controls, the second screen, the library, builds, mods, '
                       'saves and more',
        'labels': ['feature-request'],
        'body': [
            md('One idea per post: it is easier to discuss and to close when done. First search the open issues, and add a 👍 to an existing '
               f'one instead of a new one. {LANGUAGE}\n'),
            pick('area', 'Area', [
                'Frame rate, speed or frame generation',
                'Picture: resolution, upscaling, HDR, effects',
                'Controls, gyro, controllers or on-screen layouts',
                'The second screen or companions',
                'The library, game formats or importing (for example compressed games)',
                'Builds: speed, storage, the build folder',
                'Mods',
                'Saves',
                'GPU drivers',
                'Online or local multiplayer',
                'The app\'s screens and settings',
                'Switch 2 games (the Switch 2 button)',
                'Preparing a game on a PC (tools/pc-prep)',
                'Something else',
            ]),
            text('idea', 'The idea', 'What the app should do, as you would use it.', required=True),
            text('why', 'Why', 'What it would make possible or easier, and for which games or devices.'),
            line('device', 'Your device', 'If it matters: the model and its chip.', 'Samsung Galaxy Z Fold 6, Snapdragon 8 Gen 3 (Adreno 750)'),
            anything('How another app does it, a sketch or a screenshot, details of how it should behave.'),
            checks('checks', 'Before sending', [('I searched the open issues, and this is not one of them.', True)]),
            checks('rules', 'Rules', [("My post has no game files, keys, firmware or links to them, and doesn't ask for any.", True)]),
        ],
    }


def host_gap():
    return {
        'name': 'Core fix request',
        'description': 'A game works only with a profile key or option (for example core_preempt). Ask for the fix in the core so '
                       'every game gets it',
        'labels': ['host-gap'],
        'body': [
            md('A game profile makes a game better than on the console; it should never be what makes the game work. When a game needs a key '
               'or a DM_ switch to draw or run correctly, the cause is in the shared core, and this form asks for that fix so every game gets it '
               '(peanuts-docs/project/ARCHITECTURE.md). You can keep the key in your profile pull request meanwhile: link this issue in it. The '
               'maintainer reads these in the triage pass. '
               f'{LANGUAGE}\n'),
            line('game', 'Game', 'Its name, title ID and version, as its card or sheet shows them.', 'Super Mario Odyssey, 0100000000010000, 1.4.1',
                 required=True),
            line('workaround', 'Key or switch that makes it work', 'The game.tsv key or DM_ switch, and its value.', 'core_preempt lock',
                 required=True),
            text('without', 'What happens without it', 'What you see or hear, and where in the game.', required=True),
            line('device', 'Device and GPU driver', 'Device, chip, Android version, and the driver (Turnip and its version, or the system driver).',
                 'Samsung Galaxy Z Fold 6, Snapdragon 8 Gen 3 (Adreno 750), Android 15, Turnip Gen8 V39', required=True),
            line('pr', 'Profile pull request', 'Its number, if there is one.', '#1234'),
            text('log', 'Log, if you can', 'Drag in the log of a run without the key: hold the game\'s cover › **Help** › **Share log…** and pick **Newest game run** when it asks. ' + LOG_PRIVATE),
            checks('rules', 'Rules', [("My post has no game files, keys, firmware or links to them, and doesn't ask for any.", True)]),
        ],
    }


def question():
    return {
        'name': 'Question, device report or development topic',
        'description': 'Ask how something works, tell how a game runs on your device, or discuss how to build or contribute something',
        'body': [
            md(ASK_FIRST + 'Or post it here.\n'
               'For a problem, use **Game problem**, **Build problem**, **Setup or app problem** or **PC prepare tool problem**: their logs '
               'and details are what a problem is traced with. For a wish, **Feature request**; a wish for a new game goes to '
               f'[Discussions › Ideas]({IDEAS}). Questions are welcome in [Discussions]({REPO}/discussions) too.\n'
               f'**No game files, keys, firmware or links to them**: don\'t share them, offer them or ask where to get them. {APP} '
               f'works with your own dump of a game you own. Posts that break this are edited or removed. {LANGUAGE}\n'),
            pick('kind', 'What is this?', [
                f'A question about using {APP}',
                'A device report: how a game runs on my device',
                'A development topic (how to build, change or contribute something)',
                'A mistake in the README, the FAQ or the wiki',
                'Something else',
            ]),
            text('body', 'Your post', 'What you want to know or tell, and why. For a device report: the game and its version, the device, the '
                                      'driver, the settings and how it runs. For development, the part of the code you are looking at and '
                                      'what you have read or tried so far.', required=True),
            line('context', 'Device, app version and game, if they matter', placeholder=f'Samsung Galaxy Z Fold 6, {APP} {current()}, Mario Kart 8 Deluxe'),
            text('links', 'Logs, screenshots or links', 'Anything that goes with the post. ' + LOG_PRIVATE),
            checks('rules', 'Rules', [("My post has no game files, keys, firmware or links to them, and doesn't ask for any.", True)]),
        ],
    }


# 3DECKER begin: a report of what works, so the driver and settings that run a game well on a device can be found by others
def works_report():
    return {
        'name': 'It works on my device (driver and settings)',
        'description': 'Tell which driver and settings run a game well on your device, so others with the same device can use them',
        'labels': ['compatibility'],
        'body': [
            md(APP_FIRST + 'Or fill in this form.\n'
               'Thanks for sharing what works. Others with the same chip look these reports up to set a game up, so the driver and the '
               'settings are the heart of it. Most fields are a pick from a list.\n'
               '**The game has a problem** instead? Use **Game problem**.\n'
               f'{NO_FILES} {LANGUAGE}\n'),
            APP_DETAILS,
            *from_app(CONSOLE, *game_fields('the one you played')),
            pick('rating', 'How it runs', [
                'Perfect: plays from start to end as on the console',
                'Great: small glitches that do not get in the way',
                'Playable: it can be finished, with glitches or slowdowns',
                'Starts, but cannot be played far',
                'Does not start',
            ]),
            pick('fps', 'Frame rate while playing', [
                'Steady at the game\'s own rate (30 or 60)',
                'Mostly at its rate, with drops in busy places',
                'Often below its rate',
                "I don't know",
            ]),
            line('hours', 'How far you played', 'Where in the game, or for how long.', 'World 3, about 4 hours'),
            *from_app(release(), APK, *DEVICE, *DRIVER,
            pick('settings', 'Settings you changed for this game', [
                'Nothing, all as they came',
                'Console mode (docked or handheld)',
                'Resolution, its scale, or Dynamic resolution',
                'Upscaler or FSR sharpness',
                'Frame rate cap (not "Game owned")',
                'Hold 60 fps',
                'Frame generation',
                'Processor cores',
                'RAM saver',
                'Advanced switches, Tester settings or extra environment',
                'Mods (say which below)',
            ], 'Pick all that apply, and give their values below.', multiple=True)),
            text('values', 'The values of those settings', 'What each one is set to, so someone can copy them (the app writes them in the box '
                 'above). A screenshot of the game\'s settings works too.', 'Console mode: docked\nResolution scale: 1.5x\nFrame rate cap: 30\nDriver: Turnip Gen8 V39'),
            pick('heat', 'Heat and battery', [
                'Stays cool',
                'Warm, fine for long sessions',
                'Hot after a while',
                'Too hot, or the app warns about heat',
                'Played on a charger or with a cooler',
            ], required=False),
            anything('A screenshot or a short video (a link to YouTube or similar is fine), a controller, or anything that made a difference.'),
            rules(),
        ],
    }
# 3DECKER end


def with_notice(make):
    """The form, its first text block starting with NO_REQUESTS (so the notice is the first thing a form shows)"""
    def made():
        f = make()
        first = f['body'][0]['attributes']
        first['value'] = NO_REQUESTS + '\n' + first['value']
        return f
    return made


FILES = {
    '1_game_problem.yml': with_notice(game_problem),
    '2_build_problem.yml': with_notice(build_problem),
    '3_setup_problem.yml': with_notice(setup_problem),
    '4_builder_problem.yml': with_notice(builder_problem),
    '5_core_fix_request.yml': host_gap,
    '6_feature_request.yml': with_notice(feature_request),
    '7_question.yml': with_notice(question),
    '8_works_report.yml': with_notice(works_report),   # 3DECKER
}


# ---- YAML ----

def q(s):
    return json.dumps(s, ensure_ascii=False)


def block(lines, key, s, indent):
    lines.append(' ' * indent + f'{key}: ' + ('|' if s.endswith('\n') else '|-'))   # |- keeps a text without a final line end as it is
    for ln in s.rstrip('\n').split('\n'):
        lines.append((' ' * (indent + 2) + ln) if ln else '')


def render(form):
    out = ['# Written by peanuts/scripts/issue_forms.py: change that script, then run it.', f'name: {q(form["name"])}',
           f'description: {q(form["description"])}']
    if form.get('labels'):
        out.append('labels: [' + ', '.join(q(x) for x in form['labels']) + ']')
    out.append('body:')
    for e in form['body']:
        out.append(f'  - type: {e["type"]}')
        if 'id' in e:
            out.append(f'    id: {e["id"]}')
        out.append('    attributes:')
        for k, v in e['attributes'].items():
            if k == 'options':
                out.append('      options:')
                for o in v:
                    if isinstance(o, dict):
                        out.append(f'        - label: {q(o["label"])}')
                        if o.get('required'):
                            out.append('          required: true')
                    else:
                        out.append(f'        - {q(o)}')
            elif isinstance(v, bool):
                out.append(f'      {k}: {"true" if v else "false"}')
            elif '\n' in v:
                block(out, k, v, 6)
            else:
                out.append(f'      {k}: {q(v)}')
        if e.get('validations'):
            out.append('    validations:')
            out.append('      required: true')
    return '\n'.join(out) + '\n'


def main(argv):
    check = '--check' in argv
    bad = []
    for name, make in FILES.items():
        path = FORMS / name
        want = render(make())
        if check:
            if not path.is_file() or path.read_text(encoding='utf-8') != want:
                bad.append(name)
        else:
            path.write_text(want, encoding='utf-8', newline='\n')
    extra = sorted(p.name for p in FORMS.glob('*.yml') if p.name != 'config.yml' and p.name not in FILES)
    if extra:
        print('forms this script does not write: ' + ', '.join(extra))
        return 1
    if bad:
        print('out of date (run python3 peanuts/scripts/issue_forms.py): ' + ', '.join(bad))
        return 1
    print('issue forms: ' + ('up to date' if check else 'written') + f' ({len(FILES)})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
