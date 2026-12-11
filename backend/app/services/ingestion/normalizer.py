"""Deterministic date/timezone normalization and clarification request generation."""

from datetime import datetime, timedelta, timezone
import re

from app.schemas.ingestion import ExtractedRecruitmentData

IST_TZ = timezone(timedelta(hours=5, minutes=30))

CRITICAL_FIELDS: dict[str, str] = {
    "company_name": "What is the recruiting company's exact legal/brand name?",
    "job_role": "What is the exact job role/designation?",
    "eligible_departments": "Which exact department codes (e.g., CSE, IT, ECE, EEE, MECH, CIVIL) are eligible?",
    "graduation_batch": "Which graduation batch year(s) (e.g., 2026) are eligible?",
    "min_cgpa": "What is the minimum required CGPA (or confirm if there is no CGPA cutoff)?",
    "allowed_active_backlogs": "How many active backlogs are permitted (e.g., 0)?",
    "registration_deadline": "What is the exact registration deadline date, time, and timezone?",
}


def normalize_datetime_to_utc(raw_value: str | None) -> str | None:
    """Normalize common date/time strings (including IST) to ISO-8601 UTC."""
    if not raw_value:
        return None
    cleaned = raw_value.strip()
    if not cleaned:
        return None

    # Handle trailing Z
    iso_candidate = cleaned.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST_TZ)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        pass

    has_ist = bool(re.search(r"\bIST\b", cleaned, flags=re.IGNORECASE))
    cleaned_no_tz = re.sub(r"\b(IST|UTC|GMT)\b", "", cleaned, flags=re.IGNORECASE).strip()

    patterns = [
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %I:%M %p",
        "%Y-%m-%d",
        "%d %b %Y %I:%M %p",
        "%d %b %Y %H:%M",
        "%d %b %Y",
        "%d %B %Y %I:%M %p",
        "%d %B %Y %H:%M",
        "%d %B %Y",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y %I:%M %p",
        "%d/%m/%Y",
        "%d-%m-%Y %H:%M",
        "%d-%m-%Y",
    ]
    for fmt in patterns:
        try:
            dt = datetime.strptime(cleaned_no_tz, fmt)
            tz = timezone.utc if ("UTC" in cleaned.upper() and not has_ist) else IST_TZ
            dt = dt.replace(tzinfo=tz)
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue

    return cleaned


def build_clarification_questions(extracted: ExtractedRecruitmentData) -> list[str]:
    """Generate deterministic clarification questions for missing or ambiguous criteria."""
    questions: list[str] = []

    for field_name, prompt in CRITICAL_FIELDS.items():
        val = getattr(extracted, field_name)
        is_missing = val is None or (isinstance(val, list) and len(val) == 0)
        if is_missing or field_name in extracted.missing_information:
            if prompt not in questions:
                questions.append(prompt)

    for amb in extracted.ambiguous_conditions:
        q = f"Clarify ambiguous condition from document: '{amb}'"
        if q not in questions:
            questions.append(q)

    return questions
