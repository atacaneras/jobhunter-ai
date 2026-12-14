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
    skill_score, matched_skills, missing_skills = (
        calculate_skill_match(profile.skills, job)
    )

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

    if matched_skills:
        reasons.append(
            f"{len(matched_skills)} becerin ilanda belirtiliyor."
        )

    if title_score is not None and title_score >= 70:
        reasons.append("Pozisyon hedeflerinle uyumlu.")

    if experience_score is not None and experience_score >= 70:
        reasons.append("Deneyim seviyen ilanla uyumlu.")

    if location_score == 100:
        reasons.append("Tercih ettiğin konumla eşleşiyor.")

    if work_mode_score == 100:
        reasons.append("Tercih ettiğin çalışma modeliyle eşleşiyor.")

    return {
        "match_score": match_score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "match_reasons": reasons,
    }
