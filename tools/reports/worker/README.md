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
