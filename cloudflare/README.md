# Private site on Cloudflare (free plan)

Every page and data file needs the password. To open the NEPSE Breadth page (`breadth.html`) to everyone, set `BREADTH_OPEN = true` in `worker.js`; the rest stays locked and visitors without a login land on Breadth. The journal, watchlists, drawings, layouts and settings are saved online so all devices match.

- `worker.js`: login check in front of every file. `PUBLIC` lists the files that open with the Breadth page; anything else is always locked. Also the online store (a Durable Object with SQLite) and its daily backups.
- `login.js`: the login page.
- `sync.js`: runs first on each page, sends changes and fetches newer ones. If the journal, watchlists or drawings changed on two devices, it asks which to keep.
- `build.mjs`: makes `dist/` (the files to serve) and adds `sync.js` to each page. The pages in the repository are not changed.
- `../mydata.html`: save or load everything a browser keeps. Used to move data from the old address, and for backups.

## Setup

1. Cloudflare dashboard → Workers & Pages → Create → import this GitHub repository. Deploy command: `npx wrangler deploy` (it runs the build itself). Each push to `main`, including the daily data updates, then publishes again.
2. In the Worker's settings add a **secret** named `LOGIN_PASSWORD`, at least 12 characters. Until then all private pages stay closed.
3. On the old address open `mydata.html` → Save my data. On the new address open `mydata.html` → Choose file.

Changing `LOGIN_PASSWORD` logs every device out. Eight wrong tries from one address, or 100 in total within an hour, pause new logins for a while.

## Try it on a computer

Put `LOGIN_PASSWORD="some long password"` in `.dev.vars` (never committed), then `npx wrangler dev`.
