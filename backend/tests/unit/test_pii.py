from app.services.pii import redact_pii

SAMPLE = """
Jane Doe
jane.doe@example.com
+1 (415) 555-0100
Gender: Female
DOB: 12 March 1994
123 Main Street
https://linkedin.com/in/janedoe
SSN: 123-45-6789
Built a Python API at Acme.
"""


def test_redacts_contact_and_identity_keeps_job_evidence():
    out = redact_pii(
        SAMPLE,
        emails=["jane.doe@example.com"],
        phones=["+1 (415) 555-0100"],
        names=["Jane Doe"],
    )
    assert "jane.doe@example.com" not in out.lower()
    assert "555-0100" not in out
    assert "linkedin.com" not in out.lower()
    assert "123-45-6789" not in out
    assert "123 Main Street" not in out
    assert "Gender: Female" not in out
    assert "[EMAIL]" in out
    assert "[PHONE]" in out
    assert "[URL]" in out
    assert "[ADDRESS]" in out
    assert "Python" in out
    assert "Acme" in out


def test_empty_text_is_empty():
    assert redact_pii("") == ""
