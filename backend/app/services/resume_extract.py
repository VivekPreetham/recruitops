import re
from datetime import UTC, datetime
from decimal import Decimal

PARSER_VERSION = "extract-v1"

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}"
)
MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
RANGE_RE = re.compile(
    rf"(?P<start>(?:{MONTH}\s+)?(?P<start_year>19\d{{2}}|20\d{{2}}))\s*"
    r"[-–—]\s*"
    rf"(?P<end>Present|Current|(?:{MONTH}\s+)?(?P<end_year>19\d{{2}}|20\d{{2}}))",
    re.IGNORECASE,
)


def extract_fields(text: str) -> dict:
    emails = list(dict.fromkeys(EMAIL_RE.findall(text)))
    phones = list(dict.fromkeys(p.strip() for p in PHONE_RE.findall(text)))
    ranges = []
    for m in RANGE_RE.finditer(text):
        start_year = int(m.group("start_year"))
        end_raw = m.group("end")
        if re.fullmatch(r"Present|Current", end_raw, re.IGNORECASE):
            end_year = datetime.now(UTC).year
            end_label = "present"
        else:
            end_year = int(m.group("end_year"))
            end_label = str(end_year)
        if end_year < start_year:
            continue
        ranges.append(
            {
                "start": m.group("start").strip(),
                "end": end_label,
                "start_year": start_year,
                "end_year": end_year,
            }
        )
    return {
        "emails": emails,
        "phones": phones,
        "date_ranges": ranges,
        "full_text": text,
    }


def total_years(ranges: list[dict]) -> Decimal | None:
    if not ranges:
        return None
    span = max(r["end_year"] for r in ranges) - min(r["start_year"] for r in ranges)
    return Decimal(str(max(span, 0)))
