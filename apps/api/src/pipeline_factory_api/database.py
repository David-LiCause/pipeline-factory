"""Reads the saved results, with a login that can only read.

The tables are in Supabase, and apps/supabase/migrations/ creates them. A `sqlite:///<file>` address
reads a local file with the same tables instead, for tests.
"""

import logging
import os
import re
import sqlite3
from contextlib import closing
from typing import Any

from shared.encryption import ssl_options

URL_VAR = "METRICS_DATABASE_URL"
CONNECT_SECONDS = 4  # for each address the host has
QUERY_SECONDS = 4
ENCRYPTED = ("require", "verify-ca", "verify-full")

log = logging.getLogger(__name__)


class Unavailable(Exception):
    """The results can't be read. The message is safe to show, and never holds the login."""


def read(queries: dict[str, str], params: dict[str, Any]) -> dict[str, list[dict]]:
    """The rows of each query, by its name. Parameters are written as `%(name)s`."""
    url = os.environ.get(URL_VAR)
    if not url:
        raise Unavailable("The app isn't connected to the saved results.")
    fetch = read_sqlite if url.startswith("sqlite:///") else read_postgres
    try:
        return fetch(url, queries, params)
    except Exception as error:
        # The error's own text could include the login, so only log what kind it was.
        log.warning("Can't read the saved results (%s)", type(error).__name__)
        raise Unavailable("The saved results can't be reached right now.") from None


def read_postgres(url: str, queries: dict[str, str], params: dict[str, Any]) -> dict:
    # Loaded here, so that a problem with it can't stop the rest of the app.
    import psycopg2
    from psycopg2.extensions import parse_dsn
    from psycopg2.extras import RealDictCursor

    options = parse_dsn(url)
    if options.get("sslmode") not in ENCRYPTED:  # it's optional by default
        options["sslmode"] = "require"
    options |= ssl_options(options.get("host"))
    options |= {"connect_timeout": CONNECT_SECONDS, "cursor_factory": RealDictCursor}
    # Supabase's transaction pooler can give each transaction another connection. So use only one,
    # and set nothing outside it. psycopg2 never uses prepared statements, which would also break.
    with closing(psycopg2.connect(**options)) as connection:
        connection.set_session(readonly=True)  # part of the transaction's BEGIN
        with connection, connection.cursor() as cursor:
            cursor.execute(f"set local statement_timeout = '{QUERY_SECONDS}s'")
            found = {}
            for name, query in queries.items():
                cursor.execute(query, params)
                found[name] = [dict(row) for row in cursor.fetchall()]
            return found


def read_sqlite(url: str, queries: dict[str, str], params: dict[str, Any]) -> dict:
    file = url.removeprefix("sqlite:///")
    with closing(sqlite3.connect(":memory:", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("attach ? as metrics", (f"file:{file}?mode=ro",))
        return {
            name: [
                dict(row)
                for row in connection.execute(re.sub(r"%\((\w+)\)s", r":\1", query), params)
            ]
            for name, query in queries.items()
        }
