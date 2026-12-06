import re

from app.services.resume_extract import EMAIL_RE, PHONE_RE

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
DOB_RE = re.compile(
    r"\b(?:DOB|D\.O\.B\.|date of birth|born)\s*[:\-]?\s*[^\n,]+",
    re.IGNORECASE,
)
ADDRESS_RE = re.compile(
    r"\b\d{1,5}\s+[A-Za-z0-9.'\-]+(?:\s+[A-Za-z0-9.'\-]+)*"
    r"\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr)\b\.?",
    re.IGNORECASE,
)
GENDER_RE = re.compile(
    r"\b(?:sex|gender)\s*[:\-]\s*(?:male|female|non[-\s]?binary|other)\b",
    re.IGNORECASE,
)


def _replace_literal(text: str, needle: str, token: str) -> str:
    if not needle:
        return text
    return re.sub(re.escape(needle), token, text, flags=re.IGNORECASE)


def redact_pii(
    text: str,
    *,
    emails: list[str] | None = None,
    phones: list[str] | None = None,
    names: list[str] | None = None,
) -> str:
    """Return a copy of resume text safe to send to an LLM. Code, not a model."""
    out = text
    for email in emails or []:
        out = _replace_literal(out, email, "[EMAIL]")
    out = EMAIL_RE.sub("[EMAIL]", out)
    for phone in phones or []:
        out = _replace_literal(out, phone, "[PHONE]")
    out = PHONE_RE.sub("[PHONE]", out)
    out = URL_RE.sub("[URL]", out)
    out = SSN_RE.sub("[SSN]", out)
    out = DOB_RE.sub("[DOB]", out)
    out = ADDRESS_RE.sub("[ADDRESS]", out)
    out = GENDER_RE.sub("[GENDER]", out)
    for name in names or []:
        parts = [p for p in name.split() if len(p) > 1]
        if len(parts) >= 2:
            out = _replace_literal(out, name, "[NAME]")
        for part in parts:
            if len(part) >= 3:
                out = re.sub(rf"\b{re.escape(part)}\b", "[NAME]", out, flags=re.IGNORECASE)
    return out
