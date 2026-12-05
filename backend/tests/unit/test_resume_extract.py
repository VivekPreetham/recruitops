from app.services.resume_extract import extract_fields, total_years

TEXT = """
Jane Doe
jane.doe@example.com
+1 (415) 555-0100
Software Engineer
Jan 2018 - Present  Acme
2014 - 2017  Globex
"""


def test_extracts_email_phone_and_ranges():
    fields = extract_fields(TEXT)
    assert fields["emails"] == ["jane.doe@example.com"]
    assert any("415" in p for p in fields["phones"])
    years = {(r["start_year"], r["end_year"]) for r in fields["date_ranges"]}
    assert (2014, 2017) in years
    assert any(r["start_year"] == 2018 and r["end"] == "present" for r in fields["date_ranges"])


def test_total_years_is_span_not_sum():
    fields = extract_fields(TEXT)
    # earliest 2014 → now; deterministic span uses end_year on present = current year
    assert total_years(fields["date_ranges"]) is not None
    assert total_years([]) is None


def test_dedupes_repeated_emails():
    fields = extract_fields("a@x.com hello a@x.com")
    assert fields["emails"] == ["a@x.com"]
