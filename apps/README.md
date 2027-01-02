# Web app

Shows what Pipeline Factory is and what it has built. The main page explains what people review and how a pipeline gets
built, then lists the pipelines. Each pipeline has its own page, with its README, a graph of its data flow, what a run
costs and how much of it is tested.

Cost and test results come from the [saved results](../standards/docs/testing.md#saved-results) in Supabase. Everything
else comes from the files in this repo.

## Run it

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 22 or newer.

```sh
npm --prefix apps/web ci   # the first time, and when the packages change
make app                   # then open http://localhost:5173. Ctrl+C stops it
```

`make app` starts the web app on port 5173 and the API on port 8000. Both reload when you change their code.

**Two things are optional:**

- **To see cost and test results,** set `METRICS_DATABASE_URL` in `.env`, with the login that can only read the results.
  Without it, those two tabs say that the app isn't connected.
- **To use the run buttons,** sign in to GitHub with `gh auth login`.

### Run buttons

They only appear with `make app`, for a pipeline that has the code they need.

| Tab | Starts | |
| --- | --- | --- |
| **Cost metrics** and **Integration tests** | `integration-tests.yml` | Runs the whole pipeline in dev. It asks first, because it uses the shared limit of about 30 GiB a day |
| **Unit tests** and **Data tests** | `save-metrics.yml` | Runs the Python tests and counts the dbt models that have tests. Uses no BigQuery |

The app can't start anything else, and no prd run. It always starts from `main`, and only passes on the pipeline's name.
The API refuses a request from another website, and the hosted app refuses them all. The code is in
`routes/metrics.py` and `github.py`.

## Where things are

| Folder | What's in it |
| --- | --- |
| `web/` | The frontend: React, TypeScript, Vite and Tailwind. Pages are in `src/pages/`, and colors and motion in `src/index.css` |
| `api/` | The backend: FastAPI. It finds the pipelines and reads their READMEs with `shared/readme.py`, the intermediate tables from their dbt code, and the saved results. `local.py` starts it for `make app`, and `vercel_app.py` on Vercel |
| `supabase/` | The database tables for run costs and test coverage. [GitHub saves to them](../standards/docs/testing.md#saved-results), and the API reads them |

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

The site is read-only. Its only secret is the login for the results, which can only read them. Each merge to `main` updates it, and each pull request gets its own preview.

- **Results can be a minute old.** The API keeps each pipeline's results for 60 seconds, and a problem for 10, so that many
  visits don't open many database connections. `make app` always reads them again.
- **The browser only loads what the site itself serves,** because of the `Content-Security-Policy` in `vercel.json`. To use
  a font, image, script or API from another site, add it there, in both services. `make app` doesn't send these headers, so
  check the preview.

### Set it up once

Only the owner does this, once `vercel.json` is on `main`.

1. **Create the project:** open [vercel.com/new](https://vercel.com/new) and import this repo. If it isn't listed, click
   **Adjust GitHub App Permissions** and add it.
2. **Check two settings:** **Framework Preset** is **Services**, and **Root Directory** is the repo's root (`./`). Leave the
   rest as it is.
3. **Click Deploy.** The first deployment goes live at a `vercel.app` address.
4. **Check the site** at that address: open a pipeline, then reload its page. `/api/nope` should say "Not Found".
5. **Add the domain:** in the project, open **Settings > Domains**, click **Add Existing** and enter
   `pipeline-factory.davidlicause.com`. If Vercel shows a DNS record, add it where the domain's DNS is managed.
6. **Leave Settings > Deployment Protection** on **Standard Protection.** The domain is public, and previews need a Vercel
   login.
7. **Require the new check,** once the pull request that adds it is merged: in the repo on GitHub, open **Settings > Rules >
   Rulesets > main**. Under **Require status checks to pass**, click **Add checks**, pick `Checks / Web app` from GitHub
   Actions and save. A pull request opened before then has to merge `main` in first.
8. **Connect the results:** in Supabase, open the `pipeline-factory` project, click **Connect** and copy the **Transaction
   pooler** address, which has port 6543. Change the user from `postgres.<project>` to `metrics_reader.<project>`, and put
   in that login's password. In Vercel, open **Settings > Environment Variables** and add it as `METRICS_DATABASE_URL`, for
   **Production** only, marked **Sensitive**. Then redeploy from **Deployments**, because a change only reaches new ones.
   Without it, the two results tabs say that the app isn't connected, as they do in previews.
9. **Limit requests:** in the project, open **Firewall > Configure** and add a rule. If the **Request Path** starts with
   `/api/`, then **Rate Limit**: 60 requests in 60 seconds, by IP address. Save it, then review and publish the changes.
