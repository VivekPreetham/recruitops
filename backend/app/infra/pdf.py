from io import BytesIO


def extract_text(data: bytes) -> str:
    """Try pypdf first; fall back to pdfplumber if that yields no text."""
    text = _extract_pypdf(data)
    if text.strip():
        return text
    return _extract_pdfplumber(data)


def _extract_pypdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    parts = [(page.extract_text() or "") for page in reader.pages]
    return "\n".join(parts).strip()


def _extract_pdfplumber(data: bytes) -> str:
    import pdfplumber

    with pdfplumber.open(BytesIO(data)) as pdf:
        parts = [(page.extract_text() or "") for page in pdf.pages]
    return "\n".join(parts).strip()
