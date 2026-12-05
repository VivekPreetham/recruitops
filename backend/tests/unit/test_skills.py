from app.services.skills import _boundary_re


def test_postgres_alias_matches_word():
    assert _boundary_re("postgres").search("Used postgres and Docker")
    assert _boundary_re("postgres").search("PostgreSQL") is None  # different spelling


def test_does_not_match_inside_longer_token():
    assert _boundary_re("py").search("python") is None
    assert _boundary_re("java").search("javascript") is None
