from app.infra.pdf import extract_text
from tests.helpers import pdf_with_text


def test_extracts_plain_text_from_pdf():
    data = pdf_with_text("Hello jane@example.com")
    text = extract_text(data)
    assert "jane@example.com" in text
