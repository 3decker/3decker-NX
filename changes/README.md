# Each game's history

What was worked on for each game, for players: the game page's card "Lo que se ha trabajado en este juego", its full list and "¿Funciona mi juego?" show it.
One small fragment per change, written once; `tools/history/history.py build` makes the APK's `history.tsv` (and `history.json` for the web) from them.

- `next/<slug>.tsv`: the changes of the version not published yet. `versions.tsv` lists every version, newest first, with its date (`-` for that one).
- `X.Y.Z/<slug>.tsv`: a published version's changes. `history.py release X.Y.Z` moves `next/` there and dates it;
  `tools/release/release.ps1` runs it (and `build`) itself, with the changelog's date, and stops for the commit. The next version gets its `X.Y.Z<TAB>-` line
  with the first fragment after a release.

Every change that affects how a game runs (its profile in `dm/games/<id>/` or `s2/dm/games/<id>/`, a new profile, an engine fix made for a game's
report) adds a fragment:

```
python -I tools/history/history.py new            # asks for the game (search by name), kind, status, phones and the texts
python -I tools/history/history.py check          # every fragment valid, the APK's files up to date
python -I tools/history/history.py build          # writes android/app/src/main/assets/3decker-nx/history.tsv and history.json
python -I tools/history/history.py missing        # games changed since the last tag that have no fragment in next/
```

A fragment, key and value separated by a tab:

```
games	01005FF002E2A000
kind	estabilidad
status	en prueba
tier	todas
reports	61
es	Ya no se cierra a los pocos segundos: el juego usa el decodificador de audio Opus de una forma que la app no atendía.
pt	Não fecha mais após poucos segundos: o jogo usa o decodificador de áudio Opus de um jeito que o app não atendia.
en	No longer closes after a few seconds: the game uses the Opus audio decoder in a way the app did not handle.
```

- `kind`: nuevo, arreglo, rendimiento, gráficos, sonido, controles, estabilidad. `status`: arreglado (checked on a phone), mejorado, en prueba (not
  run on a phone yet), problema conocido. `tier`: todas, gama baja, gama media, gama alta (several with commas).
- The text is for players: plain Spanish with tú, one or two sentences, not starting with the game's name. The first sentence (up to its first `:` or
  `.`) is the entry's title in the app, so make it say what changed for the player ("Ya no se cierra…", "Vuelven la lluvia y el humo.").
- Never name another app or emulator, a `DM_`/`NX_` switch or a commit hash (`check` fails on them). Say "otro emulador" or nothing; credit and
  licences go in `NOTICE` and Settings › About, and where a fix came from goes in the internal `source` key, which is never shown.
- Phones are "gama baja / media / alta" (`tier`), never "teléfonos viejos" or "débiles".

`history.py --help` and the top of `tools/history/history.py` list every key.
