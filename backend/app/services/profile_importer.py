"""Kural tabanlı CV -> profil aktarımı.

Mevcut CV metninden LLM kullanmadan temel profil alanlarını çıkarır.
Yetenek tespiti `job_matcher` içindeki normalizasyon ve takma ad
gruplarını yeniden kullanır; böylece eşleştirme tarafıyla aynı
yazımlar üretilir.
"""

import re
from datetime import datetime, timezone

from app.models.profile import UserProfile
from app.services.job_matcher import (
    SKILL_ALIAS_GROUPS,
    SKILL_DISPLAY_NAMES,
    normalize,
)

SCALAR_FIELDS = ("full_name", "experience_level")
LIST_FIELDS = ("skills", "target_job_titles", "preferred_locations")

MAX_JOB_TITLES = 8
MAX_LOCATIONS = 5

TITLE_KEYWORDS = {
    "engineer",
    "developer",
    "programmer",
    "manager",
    "analyst",
    "designer",
    "architect",
    "consultant",
    "specialist",
    "director",
    "coordinator",
    "officer",
    "lead",
    "intern",
    "accountant",
    "teacher",
    "nurse",
    "lawyer",
    "scientist",
    "researcher",
    "administrator",
    "supervisor",
    "technician",
    "writer",
    "editor",
    "chef",
    "pilot",
    "muhendis",
    "muhendisi",
    "gelistirici",
    "gelistiricisi",
    "uzman",
    "uzmani",
    "yonetici",
    "yoneticisi",
    "mudur",
    "muduru",
    "tasarimci",
    "danisman",
    "analist",
    "stajyer",
    "ogretmen",
    "muhasebeci",
    "avukat",
    "hemsire",
}

NAME_REJECT_WORDS = {
    "cv",
    "resume",
    "curriculum",
    "vitae",
    "ozgecmis",
    "profile",
    "profil",
    "hakkimda",
    "summary",
    "ozet",
}

SECTION_STOP_WORDS = {
    "experience",
    "work experience",
    "professional experience",
    "employment",
    "employment history",
    "education",
    "projects",
    "certifications",
    "languages",
    "summary",
    "profile",
    "skills",
    "references",
    "deneyim",
    "is deneyimi",
    "egitim",
    "projeler",
    "sertifikalar",
    "diller",
    "ozet",
    "hakkimda",
    "referanslar",
}

EXPERIENCE_HEADER_RE = re.compile(
    r"^\s*(?:work\s+experience|professional\s+experience|"
    r"experience|employment(?:\s+history)?|iş\s+deneyimi|"
    r"is\s+deneyimi|deneyim(?:ler)?|kariyer)\s*:?\s*$",
    re.IGNORECASE,
)

EDUCATION_HEADER_RE = re.compile(
    r"^\s*(?:education|eğitim|egitim|akademik\s+geçmiş|"
    r"akademik\s+gecmis)\s*:?\s*$",
    re.IGNORECASE,
)

SKILL_SECTION_RE = re.compile(
    r"^\s*(?:technical\s+|core\s+|key\s+|teknik\s+)?"
    r"(?:skills|beceriler|yetkinlikler|technologies|tech\s+stack|"
    r"uzmanlık\s+alanları|uzmanlik\s+alanlari)"
    r"\s*(?:(?::|-|–|—)\s*(?P<rest>.*))?$",
    re.IGNORECASE,
)

LOCATION_LABEL_RE = re.compile(
    r"^\s*(?:preferred\s+location|location|konum|adres|address|"
    r"şehir|sehir|city|ikamet(?:gah)?)\s*[:\-–—]\s*(?P<value>.+)$",
    re.IGNORECASE,
)

NAME_LABEL_RE = re.compile(
    r"^\s*(?:ad\s*soyad|isim|full\s*name|name)\s*[:\-–—]\s*(?P<value>.+)$",
    re.IGNORECASE,
)

YEAR_RANGE_RE = re.compile(
    r"(?P<start>(?:19|20)\d{2})\s*(?:-|–|—|to|until)\s*"
    r"(?P<end>(?:19|20)\d{2}|present|current|now|devam|"
    r"günümüz|gunumuz|halen)",
    re.IGNORECASE,
)


def _contains_alias(text: str, alias: str) -> bool:
    if not alias:
        return False

    return bool(
        re.search(
            rf"(?<![a-z0-9+#]){re.escape(alias)}(?![a-z0-9+#])",
            text,
        )
    )


def _display_name(aliases) -> str:
    for alias, display in SKILL_DISPLAY_NAMES.items():
        if alias in aliases:
            return display

    return sorted(aliases)[0]


def _canonical_skill(skill: str) -> str:
    key = normalize(skill)

    for group in SKILL_ALIAS_GROUPS:
        if key in group:
            return _display_name(group)

    return skill


def _split_skill_tokens(value: str):
    for piece in re.split(r"[,;|/•·\t]+", value):
        token = piece.strip(" \t-–—*•·.")

        if not token:
            continue

        if len(token) > 50 or len(token.split()) > 5:
            continue

        if re.search(r"\b(?:19|20)\d{2}\b", token):
            continue

        if not re.search(r"[^\W\d_]", token):
            continue

        if token.endswith(":"):
            continue

        yield token


def _skills_from_sections(text: str) -> list[str]:
    skills: list[str] = []
    lines = text.splitlines()
    index = 0

    while index < len(lines):
        match = SKILL_SECTION_RE.match(lines[index])

        if not match:
            index += 1
            continue

        values = [match.group("rest") or ""]
        index += 1

        while index < len(lines) and len(values) < 15:
            line = lines[index].strip()

            if not line:
                break

            if line.endswith(":"):
                break

            if normalize(line) in SECTION_STOP_WORDS:
                break

            values.append(line)
            index += 1

        for value in values:
            for token in _split_skill_tokens(value):
                skills.append(token)

    return skills


def extract_skills(text: str) -> list[str]:
    results: list[str] = []
    seen: set[str] = set()

    def add(skill: str) -> None:
        key = normalize(skill)

        if not key or key in seen:
            return

        canonical = _canonical_skill(skill)
        canonical_key = normalize(canonical)

        if canonical_key in seen:
            return

        seen.add(canonical_key)
        results.append(canonical)

    for token in _skills_from_sections(text):
        add(token)

    normalized_text = normalize(text)

    for group in SKILL_ALIAS_GROUPS:
        if any(_contains_alias(normalized_text, alias) for alias in group):
            add(_display_name(group))

    return results


def extract_job_titles(text: str) -> list[str]:
    titles: list[str] = []
    seen: set[str] = set()

    for raw_line in text.splitlines():
        line = raw_line.strip(" \t•·*-–—")

        if not line or len(line) > 90:
            continue

        if re.search(r"\d{3,}", line):
            continue

        normalized_line = normalize(line)

        if normalized_line in SECTION_STOP_WORDS:
            continue

        parts = re.split(r"\s*[|•·]\s*|\s+[–—]\s+|\s+-\s+|@", line)

        for part in parts:
            candidate = part.strip(" \t,;.-–—")

            if not candidate or len(candidate) > 70:
                continue

            words = candidate.split()

            if not 1 <= len(words) <= 6:
                continue

            if re.search(r"\b(?:19|20)\d{2}\b", candidate):
                continue

            if re.search(r"\d|@|https?://|www\.", candidate, re.IGNORECASE):
                continue

            if candidate.endswith((".", ":", ";")):
                continue

            if re.search(r"[^\w\s.'&+/-]", candidate):
                continue

            normalized_candidate = normalize(candidate)
            candidate_words = set(normalized_candidate.split())

            if candidate_words & NAME_REJECT_WORDS:
                continue

            if not candidate_words & TITLE_KEYWORDS:
                continue

            if normalized_candidate in seen:
                continue

            seen.add(normalized_candidate)
            titles.append(re.sub(r"\s+", " ", candidate))

            if len(titles) >= MAX_JOB_TITLES:
                return titles

    return titles


def _extract_experience_years(text: str) -> float | None:
    now_year = datetime.now(timezone.utc).year
    current_section: str | None = None
    intervals: list[tuple[int, int]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()

        if not line:
            continue

        if EXPERIENCE_HEADER_RE.match(line):
            current_section = "experience"
            continue

        if EDUCATION_HEADER_RE.match(line):
            current_section = "education"
            continue

        if len(line) <= 60 and line.endswith(":"):
            current_section = None
            continue

        line_has_title = bool(
            set(normalize(line).split()) & TITLE_KEYWORDS
        )

        if current_section == "education":
            continue

        if current_section != "experience" and not line_has_title:
            continue

        for match in YEAR_RANGE_RE.finditer(line):
            start = int(match.group("start"))
            end_text = match.group("end").lower()

            if end_text.isdigit():
                end = int(end_text)
            else:
                end = now_year

            if end < start:
                continue

            intervals.append((start, end))

    if not intervals:
        return None

    intervals.sort()
    merged: list[list[int]] = []

    for start, end in intervals:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    total = sum(end - start for start, end in merged)

    return float(total) if total > 0 else None


def _derive_experience_level(years: float | None) -> str | None:
    if years is None or years < 1:
        return None

    if years < 2:
        return "entry"

    if years < 3:
        return "junior"

    if years < 5:
        return "mid"

    if years < 8:
        return "senior"

    return "lead"


def _clean_location(value: str) -> str | None:
    value = re.sub(r"\s+", " ", value).strip(" \t,;.-–—")

    if not value or len(value) > 80:
        return None

    if re.search(r"@|https?://|www\.", value, re.IGNORECASE):
        return None

    if len(re.findall(r"\d", value)) >= 7:
        return None

    return value


def extract_locations(text: str) -> list[str]:
    locations: list[str] = []
    seen: set[str] = set()

    for raw_line in text.splitlines():
        match = LOCATION_LABEL_RE.match(raw_line.strip())

        if not match:
            continue

        value = _clean_location(match.group("value"))

        if not value:
            continue

        key = normalize(value)

        if not key or key in seen:
            continue

        seen.add(key)
        locations.append(value)

        if len(locations) >= MAX_LOCATIONS:
            break

    return locations


def _clean_name(value: str) -> str | None:
    value = re.sub(r"\s+", " ", value).strip(" \t,;.-–—")

    if not value or len(value) > 60:
        return None

    words = value.split()

    if not 2 <= len(words) <= 4:
        return None

    if re.search(r"\d|@|https?://|www\.", value, re.IGNORECASE):
        return None

    if not all(
        char.isalpha() or char in " .'-"
        for char in value
    ):
        return None

    normalized_words = {normalize(word) for word in words}

    if normalized_words & NAME_REJECT_WORDS:
        return None

    if normalized_words & TITLE_KEYWORDS:
        return None

    return " ".join(words)


def extract_full_name(text: str) -> str | None:
    for raw_line in text.splitlines():
        match = NAME_LABEL_RE.match(raw_line.strip())

        if match:
            name = _clean_name(match.group("value"))

            if name:
                return name

    checked = 0

    for raw_line in text.splitlines():
        line = raw_line.strip()

        if not line:
            continue

        if line.endswith(":") or "|" in line:
            continue

        name = _clean_name(line)

        if name:
            return name

        checked += 1

        if checked >= 15:
            break

    return None


def extract_profile_data(text: str) -> dict:
    years = _extract_experience_years(text)

    return {
        "full_name": extract_full_name(text),
        "experience_level": _derive_experience_level(years),
        "skills": extract_skills(text),
        "target_job_titles": extract_job_titles(text),
        "preferred_locations": extract_locations(text),
    }


def _merge_unique(base: list[str], extra: list[str]) -> tuple[list[str], list[str]]:
    result = list(base)
    seen = {normalize(value) for value in base if normalize(value)}
    added: list[str] = []

    for value in extra:
        key = normalize(value)

        if not key or key in seen:
            continue

        seen.add(key)
        result.append(value)
        added.append(value)

    return result, added


def _profile_completeness(profile: UserProfile) -> int:
    checks = [
        bool((profile.full_name or "").strip()),
        bool((profile.headline or "").strip()),
        len((profile.summary or "").strip()) >= 30,
        bool(profile.experience_level),
        len(profile.skills or []) >= 3,
        len(profile.target_job_titles or []) >= 1,
        len(profile.preferred_locations or []) >= 1,
        len(profile.work_modes or []) >= 1,
    ]

    return round(sum(1 for check in checks if check) / len(checks) * 100)


def apply_profile_data(
    profile: UserProfile,
    extracted: dict,
    overwrite: bool = False,
) -> dict:
    applied: dict[str, list[str]] = {}
    skipped_fields: list[str] = []

    for field in SCALAR_FIELDS:
        value = extracted.get(field)

        if not value:
            continue

        current = getattr(profile, field)

        if current and not overwrite:
            skipped_fields.append(field)
            continue

        if current and normalize(str(current)) == normalize(str(value)):
            skipped_fields.append(field)
            continue

        setattr(profile, field, value)
        applied[field] = [str(value)]

    for field in LIST_FIELDS:
        values = [
            str(value).strip()
            for value in extracted.get(field) or []
            if value and str(value).strip()
        ]

        if not values:
            continue

        current = list(getattr(profile, field) or [])

        if overwrite:
            new_values, _added = _merge_unique([], values)

            if {normalize(value) for value in current} == {
                normalize(value) for value in new_values
            }:
                skipped_fields.append(field)
                continue

            setattr(profile, field, new_values)
            applied[field] = new_values
            continue

        merged, added = _merge_unique(current, values)

        if not added:
            skipped_fields.append(field)
            continue

        setattr(profile, field, merged)
        applied[field] = added

    return {
        "applied": applied,
        "skipped_fields": skipped_fields,
        "profile_completeness": _profile_completeness(profile),
    }


def import_profile_from_text(
    profile: UserProfile,
    text: str,
    overwrite: bool = False,
) -> dict:
    extracted = extract_profile_data(text)

    return apply_profile_data(profile, extracted, overwrite=overwrite)
