import re
import unicodedata


WEIGHTS = {
    "skills": 40,
    "title": 25,
    "experience": 15,
    "location": 10,
    "work_mode": 10,
}


def normalize(value: str | None) -> str:
    if not value:
        return ""

    value = value.casefold().replace("ı", "i")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )
    value = re.sub(r"[^a-z0-9+#.]+", " ", value)

    return " ".join(value.split())


def get_list(values) -> list[str]:
    if not isinstance(values, list):
        return []

    return [
        str(value).strip()
        for value in values
        if value and str(value).strip()
    ]


SKILL_ALIAS_GROUPS = [
    {"c#", "c sharp", "csharp"},
    {"postgresql", "postgres"},
    {"javascript", "js"},
    {"react", "react.js", "reactjs"},
    {".net", "dotnet"},
    {"asp.net core", "asp.net", "aspnet core", "aspnetcore"},
    {"c++", "cpp"},
    {"kubernetes", "k8s"},
    {"mongodb", "mongo"},
    {"mysql", "mariadb"},
    {"aws", "amazon web services"},
    {"azure", "microsoft azure"},
    {"gcp", "google cloud", "google cloud platform"},
    {"sql server", "mssql", "ms sql server"},
    {"vue", "vue.js", "vuejs"},
    {"react native", "reactnative"},
    {"html", "html5"},
    {"css", "css3"},
    {"sass", "scss"},
    {"tailwind", "tailwind css", "tailwindcss"},
    {"entity framework core", "ef core", "entity framework", "efcore"},
    {"ci cd", "cicd", "continuous integration", "continuous delivery"},
    {"restful apis", "rest api", "rest apis", "restful"},
    {"jwt", "json web token", "jsonwebtoken"},
    {"microservices", "microservice architecture", "microservices architecture"},
    {"node.js", "nodejs"},
    {"oop", "object oriented programming"},
]


def get_skill_aliases(skill: str) -> set[str]:
    normalized = normalize(skill)

    for group in SKILL_ALIAS_GROUPS:
        if normalized in group:
            return group

    return {normalized}


SKILL_DISPLAY_NAMES = {
    "c#": "C#",
    "postgresql": "PostgreSQL",
    "javascript": "JavaScript",
    "react": "React",
    ".net": ".NET",
    "asp.net core": "ASP.NET Core",
    "c++": "C++",
    "kubernetes": "Kubernetes",
    "mongodb": "MongoDB",
    "mysql": "MySQL",
    "aws": "AWS",
    "azure": "Azure",
    "gcp": "GCP",
    "sql server": "SQL Server",
    "vue": "Vue.js",
    "react native": "React Native",
    "html": "HTML",
    "css": "CSS",
    "sass": "Sass",
    "tailwind": "Tailwind CSS",
    "entity framework core": "Entity Framework Core",
    "ci cd": "CI/CD",
    "restful apis": "REST API",
    "jwt": "JWT",
    "microservices": "Microservices",
    "node.js": "Node.js",
    "oop": "OOP",
}

MISSING_SKILL_LIMIT = 3
SUGGESTION_LIMIT = 2


def _skill_display_name(aliases: set[str] | frozenset[str]) -> str:
    for alias, display in SKILL_DISPLAY_NAMES.items():
        if alias in aliases:
            return display

    return sorted(aliases)[0]


def _text_contains_skill(text: str, alias: str) -> bool:
    return bool(
        re.search(
            rf"(?<![a-z0-9+#]){re.escape(alias)}(?![a-z0-9+#])",
            text,
        )
    )


def get_missing_job_skills(
    profile_skills,
    job,
    limit: int = MISSING_SKILL_LIMIT,
) -> list[str]:
    """İlanın istediği ama profilde bulunmayan yetkinlikleri döndür.

    Önce ilanın kendi yetkinlik listesi, ardından ilan metninde geçen
    bilinen teknoloji grupları kullanılır. Aynı grubun farklı yazımları
    ve birbirinin başlığı niteliğindeki gruplar (React / React Native)
    tek kez listelenir.
    """
    profile_aliases: set[str] = set()

    for skill in get_list(profile_skills):
        profile_aliases.update(get_skill_aliases(skill))

    job_text = normalize(
        " ".join([
            job.title or "",
            job.description or "",
            " ".join(get_list(job.skills)),
        ])
    )

    if not job_text:
        return []

    candidates: list[tuple[str, frozenset[str]]] = []
    seen_groups: set[frozenset[str]] = set()

    for skill in get_list(job.skills):
        aliases = frozenset(get_skill_aliases(skill))

        if aliases in seen_groups:
            continue

        seen_groups.add(aliases)
        candidates.append((skill, aliases))

    for group in SKILL_ALIAS_GROUPS:
        aliases = frozenset(group)

        if aliases in seen_groups:
            continue

        if not any(
            alias in job_text and _text_contains_skill(job_text, alias)
            for alias in aliases
        ):
            continue

        seen_groups.add(aliases)
        candidates.append((_skill_display_name(aliases), aliases))

    missing: list[str] = []
    selected_aliases: set[str] = set()

    for display, aliases in candidates:
        if aliases & profile_aliases:
            continue

        # React ile React Native gibi iç içe grupları yalnızca bir kez göster.
        if any(
            selected == alias or selected.startswith(f"{alias} ")
            for selected in selected_aliases
            for alias in aliases
        ):
            continue

        missing.append(display)
        selected_aliases.update(aliases)

        if len(missing) >= limit:
            break

    return missing


def build_match_suggestions(missing_skills) -> list[str]:
    return [
        f"İlanda {skill} isteniyor; profiline ekleyebilirsin."
        for skill in get_list(missing_skills)[:SUGGESTION_LIMIT]
    ]


def calculate_skill_match(profile_skills, job) -> tuple[int | None, list, list]:
    profile_skills = get_list(profile_skills)

    if not profile_skills:
        return None, [], []

    job_text = normalize(" ".join([
        job.title or "",
        job.description or "",
        " ".join(get_list(job.skills)),
    ]))

    if not job_text:
        return None, [], []

    matched = []
    missing = []

    for skill in profile_skills:
        aliases = get_skill_aliases(skill)
        found = False

        for alias in aliases:
            if not alias:
                continue

            pattern = (
                rf"(?<![a-z0-9+#])"
                rf"{re.escape(alias)}"
                rf"(?![a-z0-9+#])"
            )

            if re.search(pattern, job_text):
                found = True
                break

        if found:
            matched.append(skill)
        else:
            missing.append(skill)

    score = round(len(matched) / len(profile_skills) * 100)

    return score, matched, missing


def calculate_title_match(target_titles, job_title: str) -> int | None:
    target_titles = get_list(target_titles)

    if not target_titles:
        return None

    normalized_job = normalize(job_title)

    if not normalized_job:
        return None

    job_words = set(normalized_job.split())

    # Birbirinden farklı uzmanlık alanlarını ayırt et.
    contradictory_terms = {
        ("backend", "frontend"),
        ("frontend", "backend"),
    }

    best_score = 0

    for target in target_titles:
        normalized_target = normalize(target)

        if not normalized_target:
            continue

        # Tam pozisyon ifadesi veya daha uzun unvan içindeki eşleşme.
        if f" {normalized_target} " in f" {normalized_job} ":
            return 100

        target_words = set(normalized_target.split())

        # Backend ve Frontend gibi çelişen uzmanlıkları eşleştirme.
        if any(
            (target_word, job_word) in contradictory_terms
            for target_word in target_words
            for job_word in job_words
        ):
            continue

        if target_words:
            score = len(target_words & job_words) / len(target_words)
            best_score = max(best_score, round(score * 100))

    return best_score

def calculate_experience_match(
    profile_level: str | None,
    job_level: str | None,
) -> int | None:
    if not profile_level or not job_level:
        return None

    levels = {
        "intern": 0,
        "internship": 0,
        "entry": 1,
        "entry level": 1,
        "junior": 1,
        "mid": 2,
        "mid level": 2,
        "intermediate": 2,
        "senior": 3,
        "lead": 4,
        "principal": 4,
        "executive": 4,
    }

    profile_value = levels.get(normalize(profile_level))
    job_value = levels.get(normalize(job_level))

    if profile_value is None or job_value is None:
        return None

    difference = abs(profile_value - job_value)

    return max(0, 100 - difference * 35)


def calculate_location_match(
    preferred_locations,
    job_location: str | None,
    job_country: str | None,
    open_to_relocation: bool = False,
) -> int | None:
    preferred_locations = get_list(preferred_locations)

    if not preferred_locations:
        return None

    if not job_location and not job_country:
        return None

    job_text = normalize(" ".join([
        job_location or "",
        job_country or "",
    ]))

    for location in preferred_locations:
        normalized_location = normalize(location)

        if normalized_location and normalized_location in job_text:
            return 100

    return 50 if open_to_relocation else 0


def calculate_work_mode_match(
    preferred_modes,
    job_work_mode: str | None,
) -> int | None:
    preferred_modes = get_list(preferred_modes)

    if not preferred_modes or not job_work_mode:
        return None

    aliases = {
        "remote": {"remote", "remotely", "uzaktan", "work from home"},
        "hybrid": {"hybrid", "hibrit"},
        "onsite": {"onsite", "on site", "office", "ofisten", "ofis"},
    }

    preferred_normalized = set()

    for mode in preferred_modes:
        normalized_mode = normalize(mode)

        if normalized_mode == "office":
            normalized_mode = "onsite"

        preferred_normalized.add(normalized_mode)

    job_mode = normalize(job_work_mode)

    for preferred in preferred_normalized:
        accepted_values = aliases.get(preferred, {preferred})

        if job_mode in accepted_values:
            return 100

        if any(
            re.search(
                rf"(?<![a-z0-9]){re.escape(value)}(?![a-z0-9])",
                job_mode,
            )
            for value in accepted_values
        ):
            return 100

    return 0


def calculate_job_match(profile, job) -> dict:
    skill_score, matched_skills, _profile_only_skills = (
        calculate_skill_match(profile.skills, job)
    )

    missing_skills = get_missing_job_skills(profile.skills, job)

    title_score = calculate_title_match(
        profile.target_job_titles,
        job.title,
    )

    experience_score = calculate_experience_match(
        profile.experience_level,
        job.experience_level,
    )

    location_score = calculate_location_match(
        profile.preferred_locations,
        job.location,
        job.country,
        profile.open_to_relocation,
    )

    work_mode_score = calculate_work_mode_match(
        profile.work_modes,
        job.work_mode,
    )

    criteria = [
        ("skills", skill_score),
        ("title", title_score),
        ("experience", experience_score),
        ("location", location_score),
        ("work_mode", work_mode_score),
    ]

    active_weight = sum(
        WEIGHTS[name]
        for name, score in criteria
        if score is not None
    )

    if active_weight:
        match_score = round(
            sum(
                WEIGHTS[name] * score
                for name, score in criteria
                if score is not None
            ) / active_weight
        )
    else:
        match_score = 0

    reasons = []
    why_low = []

    if matched_skills:
        reasons.append(f"{len(matched_skills)} becerin ilanda belirtiliyor.")
    elif job.skills:
        top_missing = ", ".join(missing_skills[:3])
        if top_missing:
            why_low.append(f"İlanda geçen beceriler profilde yok: {top_missing}.")
        else:
            why_low.append("İlanda geçen beceriler profilinde görünmüyor.")

    if title_score is not None and title_score >= 70:
        reasons.append("Pozisyon hedeflerinle uyumlu.")
    elif title_score is not None and title_score < 40:
        targets = ", ".join(get_list(profile.target_job_titles)[:2])
        if targets:
            why_low.append(f"Pozisyon başlığı hedeflerinden uzak (hedef: {targets}).")
        else:
            why_low.append("Pozisyon başlığı hedeflerinden uzak; profiline hedef pozisyon ekle.")

    if experience_score is not None and experience_score >= 70:
        reasons.append("Deneyim seviyen ilanla uyumlu.")
    elif experience_score is not None and experience_score < 40:
        if profile.experience_level and job.experience_level:
            why_low.append(f"Deneyim seviyesi uyuşmuyor (sen: {profile.experience_level}, ilan: {job.experience_level}).")
        else:
            why_low.append("Deneyim seviyesi net değil; profiline deneyim seviyesi ekle.")

    if location_score == 100:
        reasons.append("Tercih ettiğin konumla eşleşiyor.")
    elif location_score == 0 and (profile.preferred_locations or []):
        wanted = ", ".join(get_list(profile.preferred_locations)[:2])
        why_low.append(f"Konum tercihinle eşleşmiyor ({wanted})." if wanted else "Konum tercihinle eşleşmiyor.")

    if work_mode_score == 100:
        reasons.append("Tercih ettiğin çalışma modeliyle eşleşiyor.")
    elif work_mode_score == 0 and (profile.work_modes or []):
        wanted = ", ".join(get_list(profile.work_modes)[:2])
        why_low.append(f"Çalışma modeli uyuşmuyor ({wanted})." if wanted else "Çalışma modeli tercihinle eşleşmiyor.")

    if not profile.skills and not profile.target_job_titles and not profile.experience_level:
        why_low = ["Profilin çok boş; beceri, hedef pozisyon ve deneyim seviyesi ekledikçe eşleşme doğruluğu artar."]

    return {
        "match_score": match_score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "suggestions": build_match_suggestions(missing_skills),
        "match_reasons": reasons,
        "why_low": why_low[:3],
    }
