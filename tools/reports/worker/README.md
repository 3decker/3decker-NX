# Reports Worker: Report from another emulator (`/other`, app 1.6.2+)

The reports Worker's source lives in the reports repository (`3decker/3decker-NX-reports`, folder `worker/`). These files are the part made for
the app's **Settings › Help › Report from another emulator** (`OtherEmuReport.java`), to be copied there:

- `otheremu.js`: the route `POST /other` (copy beside `worker.js`).
- `worker.js.patch`: the three lines that wire it into `worker.js` (`git apply tools/.../worker.js.patch` from the reports repository's root, or by hand).
- `otheremu.test.mjs`: its tests, `node --test otheremu.test.mjs` beside `otheremu.js`.

## Deploying (the owner)

1. Copy `otheremu.js` and `otheremu.test.mjs` into `3decker-NX-reports/worker/`, apply `worker.js.patch` to `worker/worker.js`.
2. Cloudflare: the Worker `3decker-nx-reports` → *Edit code* → add the file `otheremu.js` beside `worker.js`, paste the new `worker.js` → *Deploy*.
3. GitHub token (`GITHUB_TOKEN`): the fine-grained token also needs **Contents: Read and write** on `3decker-NX-reports` (pictures and big logs are
   committed to the branch `adjuntos`). Without it the issue still opens, saying the pictures could not be saved.
4. Optional: make the labels `otro-emulador` and `no-arranca` beforehand (GitHub makes them on first use otherwise), and the branch `adjuntos`
   (the Worker makes it from the default branch the first time).

Nothing new is paid for: it uses the same free Worker, KV limits (pool `other`, 10 a sender a day) and GitHub.

## What it does

The app sends `{kind: "other_emu", title, report, what, log?, images?}`: the report's `key: value` lines (category `other_emu`, so the
compatibility table, which reads only its own categories, leaves these out), the player's words, the logs' text cleaned on the phone (no
folders, file names, e-mail, addresses or keys; at most 512 KB) and up to 3 JPEGs (1280 px, no EXIF, at most 700 KB each, base64).
The Worker checks sizes and types, commits the pictures to `adjuntos/<date>-<id>/1.jpg…` on the branch `adjuntos` (and the whole log as
`log.txt` when it does not fit in the issue), then opens the issue: the report box, the words, the pictures shown, the log folded in a
`<details>` block (its start and end when it is too long, with the link to `log.txt`). Labels: the result's (`works`, `crash`, `graphics`,
`performance`, `no-arranca`), `automatico`, `log` when there is one, then `otro-emulador`. It answers `{number, url, key}` like `/report`,
so the follow-up questions (`necesita-info`) work for these reports too.

# Reports Worker: Ask the developer (`/ask` and `/followup`, app 1.6.2+)

For the app's **Settings › Help › Ask the developer** (`AskDev.java`, `AskDevForm.java`) and its answers (`FollowUp.answer`):

- `askdev.js`: the route `POST /ask` (it replaces the `ask` function that was inside `worker.js`; the web help chat's requests work as before) and
  what `/followup/check` shows (`asksFor`, `pickAsk`). Copy beside `worker.js`.
- `worker.js.ask.patch`: the changes to `worker.js` (on top of the `/other` patch, which the reports repository already has): the `/ask` route
  calls `askdev.js`, `question()` uses `pickAsk`, `POST /followup` takes replies on `pregunta` issues, `github()` takes a method (PATCH).
- `askdev.test.mjs`: its tests. Beside `worker.js` (the reports repository) all of them run; here the three that need `worker.js` are skipped.
- `otheremu.js`: `scrubLog`'s e-mail pattern bounded (a long token without spaces took seconds of CPU; a Worker has milliseconds).

## Deploying (the owner)

1. Copy `askdev.js`, `askdev.test.mjs` and `otheremu.js` into `3decker-NX-reports/worker/`, then from that repository's root
   `git apply <3decker-NX>/tools/reports/worker/worker.js.ask.patch`. Check: `node --test worker/askdev.test.mjs worker/otheremu.test.mjs`.
2. Cloudflare: the Worker `3decker-nx-reports` → *Edit code* → add the file `askdev.js` beside `worker.js` (the modules are then `worker.js`,
   `help.js`, `compat.js`, `history.js`, `upstream.js`, `otheremu.js`, `askdev.js`), paste the new `worker.js` and `otheremu.js` → *Deploy*.
3. Nothing else: no new secret or binding (it uses `FOLLOWUP_SECRET`, `GITHUB_TOKEN` with Issues: Read and write, and the `LIMITS` KV pool `ask`).
   GitHub makes the label `app` on first use.

## What it does

The app sends `{kind: "question", source: "app", topic, lang, question, device, log?}` (topic: `start`, `prepare`, `performance`, `controls`,
`consoles` or `other`; the log: the newest game log cleaned on the phone, at most 48,000 characters; the Worker takes 64,000 and cleans it again).
The issue is `[Pregunta] <the question's start>`, labeled `pregunta`, `app` (and `log`), with the topic, language, phone line and the log folded.
It answers `{number, url, key}` (the web chat gets the same and reads only the number). The app keeps the key with its reports' keys.

Answers: on a `pregunta` issue, open or closed, the owner's newest own comment (not the Worker's log or reply posts) is returned by
`/followup/check` with `kind: "question"` and its comment id; no `necesita-info` label is needed. The app shows it once in a popup at start (a
notification too, like the reports' questions); Close or a reply marks that comment id as seen on the phone, so only a newer comment shows again.
A reply (`POST /followup`) is posted under "Respuesta de quien preguntó (desde la app)", adds the label `respondido` and opens the issue again
if it was closed. Reports keep their rules: only open and labeled `necesita-info`, and the label is swapped for `respondido` on an answer.

# Reports Worker: Request this game (`/request` and `/request/count`, app 1.6.4+)

For the app's **Request this game** (`GameRequest.java`, `GameRequestUi.java`): on the No profile yet sheet of Add game (Switch 1 and Switch 2), on a
**Not supported yet** card in All consoles, on the game page of a Library game with no profile, and on the Switch 2 side's Not a tested game sheet.

- `request.js`: the routes `POST /request` and `GET /request/count?id=<title ID>`. Copy beside `worker.js`.
- `worker.js.request.patch`: the lines that wire it into `worker.js` (on top of the `/other` and `/ask` patches, which the reports repository has).
- `request.test.mjs`: its tests, `node --test request.test.mjs` beside `request.js` (no `worker.js` needed).

## Deploying (the owner)

1. Copy `request.js` and `request.test.mjs` into `3decker-NX-reports/worker/`, then from that repository's root
   `git apply <3decker-NX>/tools/reports/worker/worker.js.request.patch`. Check: `node --test worker/request.test.mjs`.
2. Cloudflare: the Worker `3decker-nx-reports` → *Edit code* → add the file `request.js` beside `worker.js`, paste the new `worker.js` → *Deploy*.
3. Nothing else: no new secret or binding (`GITHUB_TOKEN` with Issues: Read and write, `FOLLOWUP_SECRET`, the `LIMITS` KV: pool `request`, 10 a
   sender a day; `req:id:<title ID>` keeps each game's issue and count, `req:seen:<title ID>:<hash>` counts a phone once, for a year).
   Optional: make the label `pedido-juego` beforehand (GitHub makes it on first use otherwise).

Until it is deployed the app's send fails (404) and the app offers the prefilled GitHub form instead; the count line stays hidden.

## What it does

The app sends `{kind: "game_request", title_id, name, version, console, app, device, gpu}`: the name is the file's name without its extension and without
any `[...]` tag (the Worker cleans it again and refuses a path or a document address); no file name, folder, document address or game data is sent.
The first request of a title ID opens `[Pedido de juego] <name> · <title ID> · 1 jugador` (labels `pedido-juego`, `automatico`) with a data box
(`category: game_request`). A request from another phone adds a `+1` comment with its own version, phone and GPU and raises the count in the title
(sort the label's issues by title, or read the count there); the same phone again is counted once and posts nothing (`repeat: true`). Answer:
`{number, url, count, repeat}`. `GET /request/count` answers `{id, count}` (0 when nobody asked), cached ten minutes; the app shows
"Already requested by N players" only when it answers.

# Reports Worker: a report that continues an earlier one (`/report`'s `continues`, app 1.7.0+)

For the report form's **Is this the same problem as your report #N?** (`FeedbackFlow.java`, `ReportList.earlier`; until 1.8.0 a field where the player typed the number) and
for **Does it work now?** (`WorksNow.java`, 1.8.0+): the app sends the earlier report's number as `continues` with the report.

- `continues.js`: what `/report` does with it. Copy beside `worker.js`.
- `worker.js.continues.patch`: the lines in `worker.js`'s `/report` (on top of the `/other`, `/ask` and `/request` patches, which the reports repository has).
- `askdev.js`: `APP_POSTS` also leaves out the link comment, so it is never shown to a player as the developer's question.
- `continues.test.mjs`: its tests. Beside `worker.js` (patched) all of them run; here the three that need `worker.js` are skipped.

## Deploying (the owner)

1. Copy `continues.js`, `continues.test.mjs` and `askdev.js` into `3decker-NX-reports/worker/`, then from that repository's root
   `git apply <3decker-NX>/tools/reports/worker/worker.js.continues.patch`. Check: `node --test worker/continues.test.mjs worker/askdev.test.mjs`.
2. Cloudflare: the Worker `3decker-nx-reports` → *Edit code* → add the file `continues.js` beside `worker.js`, paste the new `worker.js` and `askdev.js` → *Deploy*.
3. Nothing else: no new secret or binding. Optional: make the label `continuacion` beforehand (GitHub makes it on first use otherwise).

Until it is deployed the Worker ignores the field: the report is opened as before, unlinked.

## What it does

When `continues` is a number (or `#number`) of an issue of the reports repository, open or closed, not a pull request, not locked: the new report gets
the line `**Continúa #N / Continues #N**` above its data box and the label `continuacion`, and #N gets one comment `Continuación desde la app: #M`.
Nothing else is written to #N (no label, state or edit). Anything else (not a number, a missing issue, a pull request, GitHub not answering): the report
is opened as before. The route's checks and counts (`overLimit`, pool `report`) run first; #N gets at most 5 such comments a day (KV `cont:<day>:<N>`),
after that the new report still says "Continúa #N" but no comment is posted. A report with `follow_up: fixed`, `better` or `same` (1.8.0+) also gets the label `ya-funciona`,
`mejor-no-del-todo` or `sigue-igual`, and the comment on #N says the answer; #N is not reopened. The answer `{number, url, key}` and its follow-up key are the new issue's, as before.

# Reports Worker: players' reports per game (`GET /community.tsv`, app 1.7.0+)

> Deployed. The Worker's own `community.js` now reads the older reports from `snapshot.js` (with `reports.js`); those three and `compat.js` are kept in
> 3decker-NX-reports `worker/`. The `community.js` here is the version before that, for the tests beside it: never deploy it. The snapshot is made anew at
> each version with `tools/release/reports_snapshot.py`.

For **Settings › Help › Does my game work?** (`GameFinder.java`, `CompatList.java`). The APK carries a snapshot (`assets/3decker-nx/community.tsv`,
written at release by `tools/compat/community.py fetch`); with this route the app takes a newer one at most once a day, while the list's
**Update players' reports** switch is on. Until it is deployed the app gets a 404, ignores it and keeps the snapshot.

- `community.js`: the route (copy beside `worker.js`). Same columns and rules as `community.py`; a report without a title ID is kept by console and
  name, and the old `compatibility` issues of 3decker-NX are not read.
- `worker.js.community.patch`: the import and the route (`git apply` from the reports repository's root; it applies on top of `/request`).

Deploy: copy `community.js`, apply the patch, then in Cloudflare add `community.js` and paste the new `worker.js` → *Deploy*. It needs nothing new (the
same `GITHUB_TOKEN`, read only; one GitHub listing an hour thanks to the cache). Not tested with node on the dev PC (no node there).

## Players' names and the same report twice (after 1.7.0)

- `otheremu.js` `scrubNames`: the names a player typed (`DM_USERS`, the engines' account and keyboard lines, a co-op partner, another emulator's user or nickname) as
  `<name>`, on every route's log, title and texts. The app has the same rules (`Feedback.names`): change both.
- `twice.js`: the same post again from the same phone within 10 minutes gets the first one's number, url and key, and opens nothing. No KV write. Whatever fails there lets the post go.
- `worker.js.twice.patch`: the lines that wire both into `worker.js`. Deploying takes `twice.js` as a module too.
- `names.test.mjs`, `twice.test.mjs`: their tests (`twice.test.mjs` needs the patched `worker.js` beside it).

## Opinions of the app (`POST /opinion`, app 1.8.0+)

For the window **How is 3decker-NX going for you?** (`Opinion.java`, `OpinionForm.java`), which shows once a week at most and from Settings › Help.

- `opinion.js`: the route. Each opinion is one comment on that ISO week's issue (`[Opiniones] Semana 2026-W52 …`, label `opinion`, opened when missing). 2 a day a sender and 100
  in all, counted from the day's comments on GitHub: no KV write, so reports and requests keep theirs. The same post twice is posted once.
- `worker.js.opinion.patch`: the import and the route, on top of `/twice`. Deploying takes `opinion.js` as a module too.
- `opinion.test.mjs`: its tests, beside `otheremu.js`, `askdev.js` and `community.js` (the one through `worker.js` is skipped without it).

## Sharing the app (`POST /hit`, app 1.8.0+ and the page 3decker.github.io/3decker-NX)

`{"what":"visit"|"tap","ch":"app"|"copiar"|"qr"|"otro"}`, from the app (`X-3decker-NX: 1`) or the page (by its Origin; `OPTIONS` answered for it). Always 204 for a valid body.

- `hit.js`: one Analytics Engine point (`STATS`, dataset `nx_share`) with what, channel and day. No address, no user agent, no KV. Robots that name themselves are not counted.
- `worker.js.hit.patch`: the import and the route, on top of `/opinion`. Deploying takes `hit.js` as a module and the binding
  `{"type":"analytics_engine","name":"STATS","dataset":"nx_share"}`; without the binding it answers the same and counts nothing.
- `hit.test.mjs`: its tests, beside `otheremu.js` (the one through `worker.js` is skipped without it).

## News about a report, sound problems and "Does it work now?" (app 1.8.0+)

- `news.js`: `/followup/check` reads three lists of labelled issues, kept five minutes, instead of each report of each phone, and also answers with news (label `aviso`, kind `news`)
  when the app asks with `"news":1`; older apps get what they got. When GitHub does not answer: the last list for a day, else 503, which every app takes as "ask at the next start".
- `worker.js.news.patch`: the import, that route, the answer to a news (`Sigue pasando`: `aviso` goes, `respondido` is added, a closed report is opened again) and the labels
  `sonido` (`problem: sound`), `ya-funciona`, `mejor-no-del-todo` and `sigue-igual`, on top of `/hit`. Deploying takes `news.js` as a module too, and the new `askdev.js` and `continues.js`.
- `news.test.mjs`: its tests (those through `worker.js` are skipped without it).

**Which label an answer gets** (write the comment first, the label after): `necesita-info`, a question on an open report; `aviso`, news that need no answer (it is fixed in this
version, try this), on an open or closed report, never on one that says the game works; none, for a note between us. `respondido` is only the Worker's.

**The ratings' lines**, always the same: a game's report has `rating: 1` to `5`, `low_reasons:` (a `works` report of 3 stars or fewer: `sound`, `heat`, `slow`, `picture`, `closes`,
`other`, in that order, joined by `, `), and in an answer to "Does it work now?" `follow_up: fixed|better|same` and `continues: #N` with its own `rating:`; report #N keeps its stars.
An opinion of the app has `stars: 1` to `5` and `recommend: yes|maybe|no`. Average games and app apart. The Worker's own README has the table.
