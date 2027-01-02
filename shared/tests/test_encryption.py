"""Supabase has to prove who it is, on every connection."""

import hashlib
import ssl

import pytest

from shared.encryption import SUPABASE_CERTIFICATE, ssl_options

VERIFIED = {"sslmode": "verify-full", "sslrootcert": str(SUPABASE_CERTIFICATE)}


@pytest.mark.parametrize(
    "host", ["db.abc.supabase.co", "aws-0-us-east-1.pooler.supabase.com", "DB.ABC.SUPABASE.CO"]
)
def test_supabase_is_verified(host):
    assert ssl_options(host) == VERIFIED


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "db.example.com", "", None])
def test_other_databases_are_not(host):
    assert ssl_options(host) == {}


def test_the_certificate_is_the_one_its_notes_describe():
    notes, begin, rest = SUPABASE_CERTIFICATE.read_text().partition("-----BEGIN")
    fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert(begin + rest)).hexdigest()
    assert f"fingerprint: {bytes.fromhex(fingerprint).hex(':').upper()}\n" in notes
