-- Results for the web app: what each pipeline run cost, and how much of each pipeline is tested.
-- Exports to this database have their own schemas and login, which can't see this one.

create schema metrics;

create table metrics.runs (
    id text primary key,
    pipeline text not null, -- folder name, e.g. 'cms_medicare_ncd'
    type text not null check (type in ('tests', 'ingest', 'transform', 'export')),
    env text check (env in ('dev', 'prd')), -- empty for tests
    branch text not null,
    commit_sha text not null,
    status text not null check (status in ('running', 'passed', 'failed')),
    started_at timestamptz not null,
    duration_seconds double precision, -- empty while running
    full_run boolean not null default false, -- dropped its saved state and redid everything
    bytes_billed bigint, -- by BigQuery; empty for tests, or if it couldn't be looked up
    cost_usd double precision, -- of those bytes, at the price when it ran
    actions_url text, -- the same for every step of one run on GitHub Actions
    check ((type = 'tests') = (env is null))
);

create index on metrics.runs (pipeline, type, started_at desc);

-- One row for each run of type 'tests'.
create table metrics.coverage (
    run_id text primary key references metrics.runs (id),
    lines_covered bigint not null, -- Python, in ingest/ and export/
    lines_total bigint not null,
    tests_passed bigint not null,
    tests_failed bigint not null, -- includes tests that crashed
    models_total bigint, -- dbt models and snapshots; these three are empty without a transform
    models_tested bigint,
    keys_tested bigint
);

-- Logins. They have no password here, so they can't sign in until one is set by hand.
-- Never put a password in a migration: this repo is public.

-- For GitHub Actions: can add and update results, but not delete them or touch anything else.
create role metrics_writer with login;
grant usage on schema metrics to metrics_writer;
grant select, insert, update on all tables in schema metrics to metrics_writer;
alter default privileges in schema metrics
    grant select, insert, update on tables to metrics_writer;
alter role metrics_writer set search_path = metrics;

-- For the web app: can only read results.
create role metrics_reader with login;
grant usage on schema metrics to metrics_reader;
grant select on all tables in schema metrics to metrics_reader;
alter default privileges in schema metrics
    grant select on tables to metrics_reader;
alter role metrics_reader set search_path = metrics;
alter role metrics_reader set default_transaction_read_only = on;
