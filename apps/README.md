# Web app

Shows what Pipeline Factory is and what it has built. The main page explains what people review and how a pipeline gets
built, then lists the pipelines. Each pipeline has its own page, with its README and a graph of its data flow.

Everything comes from the files in this repo, so the app needs no login and no `.env`.

## Run it

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 22 or newer.

```sh
npm --prefix apps/web ci   # the first time, and when the packages change
make app                   # then open http://localhost:5173. Ctrl+C stops it
```

`make app` starts the web app on port 5173 and the API on port 8000. Both reload when you change their code.

## Where things are

| Folder | What's in it |
| --- | --- |
| `web/` | The frontend: React, TypeScript, Vite and Tailwind. Pages are in `src/pages/`, and colors and motion in `src/index.css` |
| `api/` | The backend: FastAPI. It finds the pipelines and reads their READMEs with `shared/readme.py`. `vercel_app.py` starts it on Vercel |
| `supabase/` | The database tables for run costs and test coverage. Nothing writes to them or reads them yet |

[`DESIGN.md`](../DESIGN.md) says how the app looks, and [`PRODUCT.md`](../PRODUCT.md) who it's for.

The main page repeats parts of the root [`README.md`](../README.md) and
[`human-vs-ai-scope.svg`](../docs/images/human-vs-ai-scope.svg). When one changes, change the other.

## Check it

```sh
make web-checks                # the frontend: a clean install, types and build
uv run pytest apps/api/tests   # the API
```

Both are part of `make unit-tests`, and of the checks on each pull request. `make web-checks` installs the packages again,
so stop `make app` first.

## Hosting

Vercel hosts the app as one site, set up in [`vercel.json`](../vercel.json):

- **`web`:** the built frontend. A path that isn't a file opens `index.html`, so links to a page work.
- **`api`:** everything under `/api`, run from source. Its install has only the `app` packages in `pyproject.toml`, without
  dlt or dbt. `excludeFiles` leaves out what the API doesn't read.

If the API starts to read another file or folder, check that `excludeFiles` doesn't leave it out.
`api/tests/test_vercel_app.py` compares the API with only those files to the one with the full repo.

The site is read-only and needs no secrets. Each merge to `main` updates it, and each pull request gets its own preview.

### Set it up once

Only the owner does this, once `vercel.json` is on `main`.

1. **Create the project:** open [vercel.com/new](https://vercel.com/new) and import this repo. If it isn't listed, click
   **Adjust GitHub App Permissions** and add it.
2. **Check two settings:** **Framework Preset** is **Services**, and **Root Directory** is the repo's root (`./`). Leave the
   rest as it is, and add no environment variables.
3. **Click Deploy.** The first deployment goes live at a `vercel.app` address.
4. **Check the site** at that address: open a pipeline, then reload its page. `/api/nope` should say "Not Found".
5. **Add the domain:** in the project, open **Settings > Domains**, click **Add Existing** and enter
   `pipeline-factory.davidlicause.com`. If Vercel shows a DNS record, add it where the domain's DNS is managed.
6. **Leave Settings > Deployment Protection** on **Standard Protection.** The domain is public, and previews need a Vercel
   login.
7. **Require the new check,** once the pull request that adds it is merged: in the repo on GitHub, open **Settings > Rules >
   Rulesets > main**. Under **Require status checks to pass**, click **Add checks**, pick `Checks / Web app` from GitHub
   Actions and save. A pull request opened before then has to merge `main` in first.

## Not built yet

- **Saved metrics:** the tables exist, but runs don't save their cost or test coverage to them.
- **Cost metrics and Test coverage tabs:** some of their code is in `web/src/components/`, copied from the Workflow Factory
  repo. No page uses it yet.
- **Animated factory:** `FactoryGraphic.tsx` and `factoryScene.ts` still draw Workflow Factory's process, so they aren't on
  the main page.
