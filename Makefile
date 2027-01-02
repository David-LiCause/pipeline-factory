# The same commands on a laptop and in GitHub Actions.
#
#   make run-pipeline name=cms_medicare_ncd
#
# Options for the run commands:
#   env=prd   prd instead of dev. Refused unless it's GitHub Actions on main
#   full=1    drop saved state and redo everything
#   limit=3   run-ingest only: load 3 pages into a local DuckDB file
# integration-tests also takes step=ingest, transform or export, and twice=1 to run it again.
#
#   make compare name=cms_medicare_ncd since=2027-01-01T15:00   its dev tables now, against then
#   make compare tables="old.a=new.b old.c=new.d"              one table against another
#   ignore=a,b leaves out more columns

.PHONY: unit-tests lint ruff-check ruff-format pytest dbt-checks dbt-parse sql-style \
	conformance-tests web-checks security python-security workflow-security package-audit \
	secret-scan install-hooks metrics save-metrics compare run-ingest run-transform run-export \
	run-pipeline integration-tests app

# Options reach the command as shell variables ($$name), never as pasted text, so they can't run code.
# shared.run checks them all, including whether prd is allowed.
run = uv run python -m shared.run $(1) "$${name:?Add name=<pipeline>}" --env $(2) \
	$(if $(filter 1,$(full)),--full) $${limit:+--limit "$$limit"}

# Checks. None of them connect to Google Cloud. Add -k to see every failure, not only the first.
# Each part of unit-tests is its own check on a pull request, so it has to work alone.

unit-tests: lint pytest dbt-checks conformance-tests web-checks security ## Every check a pull request must pass

lint: ruff-check ruff-format ## Python style

ruff-check:
	uv run ruff check .

ruff-format:
	uv run ruff format --check .

pytest: ## Python tests
	uv run pytest

dbt-checks: dbt-parse sql-style ## Parse every dbt project and check its SQL style

# Parsing needs these two set, but never connects.
dbt-parse: export GCP_PROJECT_ID = not-used
dbt-parse: export GCP_SERVICE_ACCOUNT = not-used
dbt-parse:
	@failed=0; for project in pipelines/*/transform; do \
		echo "$$project"; \
		uv run dbt deps --project-dir "$$project" --profiles-dir shared/transform && \
		uv run dbt parse --project-dir "$$project" --profiles-dir shared/transform || failed=1; \
	done; exit $$failed

sql-style:
	uv run sqlfluff lint pipelines

conformance-tests: ## Whether every pipeline has the shape that standards/ asks for
	uv run pytest standards/conformance-tests

web-checks: ## Whether the web app installs, has the right types and builds. Needs Node.js
	npm --prefix apps/web ci
	npm --prefix apps/web run build

# Security. Ordinary scanners that pass or fail: no AI, and no login needed. Exceptions go only in
# pyproject.toml, .github/zizmor.yml and .gitleaks.toml: a comment in the code can't add one.

security: python-security workflow-security package-audit secret-scan ## Scan for security problems. Add -k to see every failure

python-security:
	uv run ruff check . --config pyproject.toml --select S --ignore S603,S607 --ignore-noqa

workflow-security:
	uv run zizmor --offline --min-severity medium --no-progress --quiet .

# Only when a lock file differs from main, so that a newly reported flaw doesn't block other work. On
# main itself, when the last merge changed one.
package-audit:
	@base=$$(git merge-base origin/main HEAD); \
	if [ "$$base" = "$$(git rev-parse HEAD)" ]; then base=HEAD^1; fi; \
	if git diff --quiet "$$base" -- uv.lock apps/web/package-lock.json; then \
		echo "No lock file changed, so there are no packages to audit."; exit 0; \
	fi; \
	failed=0; \
	uv audit --frozen --preview-features audit-command || failed=1; \
	npm --prefix apps/web audit --package-lock-only --audit-level=moderate || failed=1; \
	exit $$failed

# Every commit on this branch and before it. The pre-commit hook scans each new one before it's made.
secret-scan:
	@PATH="$$PATH:$$HOME/.local/bin"; \
	command -v gitleaks >/dev/null || { echo "Install gitleaks: brew install gitleaks" >&2; exit 1; }; \
	gitleaks git --config .gitleaks.toml --ignore-gitleaks-allow --gitleaks-ignore-path /dev/null \
		--redact --verbose --no-banner --log-opts=HEAD .

install-hooks: ## Once per clone: scan every commit for secrets before it's made. Needs gitleaks
	git config core.hooksPath .github/hooks

# For the pull request

metrics: ## What a pipeline's last dev run cost, and how much of it is tested. name=shared works too
	@uv run python -m shared.metrics "$${name:?Add name=<pipeline>}"

save-metrics: ## Save test coverage for the web app. Only GitHub has the login. All pipelines, or name=
	@uv run python -m shared.metrics --save $${name:+"$$name"}

compare: ## What a change did to a pipeline's dev tables: columns, row counts and values
	@uv run python -m shared.compare $${name:+"$$name"} $${since:+--since "$$since"} \
		$${tables:+--tables "$$tables"} $${ignore:+--ignore "$$ignore"}

# Runs

run-ingest: ## Load the source tables
	@$(call run,ingest,"$${env:-dev}")

run-transform: ## Build and test the dbt models
	@$(call run,transform,"$${env:-dev}")

run-export: ## Send the marts somewhere else
	@$(call run,export,"$${env:-dev}")

run-pipeline: ## All three, in order
	@$(call run,pipeline,"$${env:-dev}")

integration-tests: ## Run a pipeline, or one step of it, against the real services. Always in dev
	@$(call run,"$${step:-pipeline}",dev)
	$(if $(filter 1,$(twice)),@$(call run,"$${step:-pipeline}",dev))

# The web app

# First time: npm --prefix apps/web ci. Needs no login or .env, but the results tabs only work with
# METRICS_DATABASE_URL in .env. pipeline_factory_api.local turns on the run buttons, which start runs on
# GitHub as you, so keep it on this machine: never give it another --host.
# The API is on port 8000, and the web app passes /api on to it. If either one stops, so does the
# other.
app: ## Start the web app on http://localhost:5173. Ctrl+C stops it
	@trap 'trap - EXIT INT TERM; kill 0' EXIT INT TERM; \
	(uv run python -m uvicorn pipeline_factory_api.local:app --app-dir apps/api/src \
		--host 127.0.0.1 --port 8000 \
		--reload --reload-dir apps/api/src --reload-dir shared; kill 0) & \
	(npm --prefix apps/web run dev -- --strictPort; kill 0) & \
	wait
