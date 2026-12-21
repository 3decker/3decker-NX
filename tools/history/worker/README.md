# Each game's history on the compatibility page

`worker.patch` is a change for the 3decker-NX-reports repository's `worker/` (the Cloudflare Worker that serves `/compat`), kept here until the owner
applies and deploys it. It adds `history.js`, which reads this repository's `android/app/src/main/assets/3decker-nx/history.json` from the public
`main` branch (raw.githubusercontent.com, no token, cached an hour like the reports), and a section "Lo que se ha trabajado en cada juego" under the
reports table in `compat.js`, with a link from each reported game's row. If the file cannot be read, the page shows the reports without it. No new
service, binding or secret.

Apply, in a clone of 3decker-NX-reports: `git apply <this repo>/tools/history/worker/worker.patch`. Test: in `worker/`, `node --test history.test.mjs`
(`HISTORY_JSON=<this repo>/android/app/src/main/assets/3decker-nx/history.json` also renders the real file). Deploying takes `history.js` beside
`compat.js` (only with the owner's OK).
