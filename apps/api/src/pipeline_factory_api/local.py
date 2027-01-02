"""The API as `make app` runs it: on this machine only, with the run buttons.

Nothing else turns the buttons on, so no setting on the hosted app can.
"""

import os

from dotenv import dotenv_values

from pipeline_factory_api.database import URL_VAR
from pipeline_factory_api.main import app
from shared.settings import ROOT

# Only this name, so the API never holds the other logins in .env.
if login := dotenv_values(ROOT / ".env").get(URL_VAR):
    os.environ.setdefault(URL_VAR, login)
app.state.runs_allowed = True

__all__ = ["app"]
