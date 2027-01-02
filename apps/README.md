# Web app

Shows what Pipeline Factory is and what it has built. The main page explains what people review and how a pipeline gets
built, then lists the pipelines. Each pipeline has its own page, with its README and a graph of its data flow.

Everything comes from the files in this repo, so the app needs no login and no `.env`.

## Run it

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/).

```sh
npm --prefix apps/web ci   # the first time, and when the packages change
make app                   # then open http://localhost:5173. Ctrl+C stops it
```

`make app` starts the web app on port 5173 and the API on port 8000. Both reload when you change their code.

## Where things are

| Folder | What's in it |
| --- | --- |
| `web/` | The frontend: React, TypeScript, Vite and Tailwind. Pages are in `src/pages/`, and colors and motion in `src/index.css` |
| `api/` | The backend: FastAPI. It finds the pipelines and reads their READMEs with `shared/readme.py` |
| `supabase/` | The database tables for run costs and test coverage. Nothing writes to them or reads them yet |

[`DESIGN.md`](../DESIGN.md) says how the app looks, and [`PRODUCT.md`](../PRODUCT.md) who it's for.

The main page repeats parts of the root [`README.md`](../README.md) and
[`human-vs-ai-scope.svg`](../docs/images/human-vs-ai-scope.svg). When one changes, change the other.

## Check it

```sh
npm --prefix apps/web run build                        # types and build. Not part of make unit-tests yet
uv run pytest apps/api/tests                           # the API. Part of make unit-tests
```

## Not built yet

- **Hosting:** the app only runs on your own machine.
- **Saved metrics:** the tables exist, but runs don't save their cost or test coverage to them.
- **Cost metrics and Test coverage tabs:** some of their code is in `web/src/components/`, copied from the Workflow Factory
  repo. No page uses it yet.
- **Animated factory:** `FactoryGraphic.tsx` and `factoryScene.ts` still draw Workflow Factory's process, so they aren't on
  the main page.
