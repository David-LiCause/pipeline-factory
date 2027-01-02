"""How to encrypt a database connection. The web app uses this too, so it only needs Python."""

from __future__ import annotations

from shared.settings import ROOT

SUPABASE_CERTIFICATE = ROOT / "shared/supabase-ca.crt"  # the file says where it's from
SUPABASE_HOSTS = (".supabase.co", ".supabase.com")  # direct connections, and the poolers


def ssl_options(host: str | None) -> dict[str, str]:
    """Supabase has to prove who it is. Any other database, such as a local one, isn't checked."""
    if (host or "").lower().endswith(SUPABASE_HOSTS):
        return {"sslmode": "verify-full", "sslrootcert": str(SUPABASE_CERTIFICATE)}
    return {}
