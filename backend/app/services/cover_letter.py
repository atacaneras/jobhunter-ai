"""Ilana ozel on yazi taslagi: profil + ilan eslesmesinden metin uretir."""

from __future__ import annotations

from app.models.job import Job
from app.models.profile import UserProfile


def _clean_text(value: str | None, limit: int = 500) -> str:
    text = " ".join((value or "").split())
    if len(text) > limit:
        text = text[: limit - 3].rstrip() + "..."
    return text


def _top_profile_skills(profile: UserProfile, limit: int = 5) -> list[str]:
    skills: list[str] = []
    for item in profile.skills or []:
        value = str(item).strip()
        if value and value not in skills:
            skills.append(value)
        if len(skills) >= limit:
            break
    return skills


def _looks_turkish(text: str) -> bool:
    lowered = f" {text.casefold()} "
    if any(ch in lowered for ch in "çğıöşü"):
        return True
    markers = (
        " ve ", " ile ", " olarak ", " deneyim", " uzman", " gelistir", " geliştiri",
        " yazilim", " yazılım", " konusunda", " yillik", " yıllık", " sirket", " şirket",
        " ekib", " gonull", " gönüll", " calis", " çalış", " odaklan", " yonet",
        " yönet", " universite", " üniversite", " lisans", " muhendis", " mühend",
    )
    return sum(1 for marker in markers if marker in lowered) >= 2


def _latest_experience_line(experiences: list | None) -> str:
    if not experiences:
        return ""
    exp = experiences[0]
    title = str(getattr(exp, "job_title", "") or "").strip()
    company = str(getattr(exp, "company", "") or "").strip()
    if title and company:
        return f"{title} at {company}"
    return title or company


def _latest_education_line(educations: list | None) -> str:
    if not educations:
        return ""
    edu = educations[0]
    degree = str(getattr(edu, "degree", "") or "").strip()
    field = str(getattr(edu, "field_of_study", "") or "").strip()
    institution = str(getattr(edu, "institution", "") or "").strip()
    parts = [part for part in [degree, field] if part]
    main = " ".join(parts) if parts else ""
    if main and institution:
        return f"{main} ({institution})"
    return main or institution


def build_cover_letter(
    profile: UserProfile,
    job: Job,
    match_data: dict,
    language: str = "en",
    *,
    experiences: list | None = None,
    educations: list | None = None,
    resume_text: str | None = None,
) -> str:
    name = (profile.full_name or "").strip() or ("Candidate" if language == "en" else "Aday")
    headline = (profile.headline or "").strip()
    summary = _clean_text(profile.summary, 700)
    matched_skills = [
        str(skill).strip()
        for skill in (match_data.get("matched_skills") or [])
        if str(skill).strip()
    ][:5]
    fallback_skills = _top_profile_skills(profile, 5)
    latest_role = _latest_experience_line(experiences)
    latest_edu = _latest_education_line(educations)

    # Profil ozeti bossa CV metninden kisa bir arka plan cikar (genel, meslek bagimsiz).
    cv_background = ""
    if not summary and resume_text:
        cv_background = _clean_text(resume_text, 350)

    # Dil karismasin: secilen dile uymayan serbest metni ekleme.
    if language == "en":
        if _looks_turkish(summary):
            summary = ""
        if _looks_turkish(cv_background):
            cv_background = ""
        if _looks_turkish(headline) and len(headline.split()) > 2:
            headline = ""
        if _looks_turkish(latest_role):
            latest_role = ""
        if _looks_turkish(latest_edu):
            latest_edu = ""
    else:
        # TR seciliyken acikca Ingilizce gorunen uzun ozetleri ekleme.
        if summary and not _looks_turkish(summary) and len(summary.split()) > 12:
            summary = ""
        if cv_background and not _looks_turkish(cv_background) and len(cv_background.split()) > 12:
            cv_background = ""

    if language == "en":
        return _build_english(
            name,
            headline,
            summary,
            matched_skills,
            fallback_skills,
            latest_role,
            latest_edu,
            cv_background,
            job,
        )
    return _build_turkish(
        name,
        headline,
        summary,
        matched_skills,
        fallback_skills,
        latest_role,
        latest_edu,
        cv_background,
        job,
    )


def _build_english(
    name: str,
    headline: str,
    summary: str,
    matched_skills: list[str],
    fallback_skills: list[str],
    latest_role: str,
    latest_edu: str,
    cv_background: str,
    job: Job,
) -> str:
    lines = [f"Dear {job.company} Hiring Team,", ""]
    intro = f"My name is {name}."
    if headline:
        intro += f" I am a {headline}."
    elif latest_role:
        intro += f" Most recently, I worked as {latest_role}."
    lines.append(intro)

    background = summary or cv_background
    if background:
        if not background.endswith((".", "!", "?")):
            background += "."
        lines.append(background)

    if latest_role and headline:
        lines.append(f"My recent experience includes working as {latest_role}.")

    if latest_edu:
        lines.append(f"My educational background includes {latest_edu}.")

    skills_to_show = matched_skills or fallback_skills
    if matched_skills:
        lines.append(
            f"My experience aligns well with what you are looking for, especially in "
            f"{', '.join(skills_to_show)}. I would welcome the opportunity to bring this "
            f"background to the {job.title} role at {job.company}."
        )
    elif skills_to_show:
        lines.append(
            f"I bring relevant strengths in {', '.join(skills_to_show)}, and I am excited "
            f"about the opportunity to apply them in the {job.title} role at {job.company}."
        )
    else:
        lines.append(
            f"I am excited about the {job.title} position at {job.company} and believe it "
            f"is a strong match for my career goals. I would value the chance to contribute "
            f"to your team."
        )

    lines.append(
        "I would appreciate the opportunity to discuss how I can contribute to your team. "
        "Thank you for your time and consideration."
    )
    lines.append("")
    lines.append("Sincerely,")
    lines.append(name)
    return "\n".join(lines)


def _build_turkish(
    name: str,
    headline: str,
    summary: str,
    matched_skills: list[str],
    fallback_skills: list[str],
    latest_role: str,
    latest_edu: str,
    cv_background: str,
    job: Job,
) -> str:
    lines = [f"{job.company} İnsan Kaynakları Ekibine,", ""]
    intro = f"Merhaba, ben {name}."
    if headline:
        intro += f" {headline} olarak çalışıyorum."
    elif latest_role:
        intro += f" Son olarak {latest_role} pozisyonunda görev aldım."
    lines.append(intro)

    background = summary or cv_background
    if background:
        if not background.endswith((".", "!", "?")):
            background += "."
        lines.append(background)

    if latest_role and headline:
        lines.append(f"Son deneyimlerim arasında {latest_role} pozisyonunda çalışmak yer alıyor.")

    if latest_edu:
        lines.append(f"Eğitim geçmişimde {latest_edu} bulunuyor.")

    skills_to_show = matched_skills or fallback_skills
    if matched_skills:
        lines.append(
            f"İlanınızda aranan niteliklerle örtüşen güçlü yönlerim arasında "
            f"{', '.join(skills_to_show)} yer alıyor. Bu deneyimi "
            f"{job.title} rolünde {job.company} bünyesinde değerlendirmekten "
            f"memnuniyet duyarım."
        )
    elif skills_to_show:
        lines.append(
            f"{', '.join(skills_to_show)} alanlarındaki yetkinliklerimi {job.title} "
            f"rolünde {job.company} ekibine değer katmak için kullanmak istiyorum."
        )
    else:
        lines.append(
            f"{job.title} pozisyonunun kariyer hedeflerimle uyumlu olduğunu "
            f"düşünüyor ve bu rolde {job.company} ekibine katkı sağlamak "
            f"istiyorum."
        )

    lines.append(
        "Görüşme fırsatı verebilirseniz çok sevinirim. İlginiz için teşekkür ederim."
    )
    lines.append("")
    lines.append("Saygılarımla,")
    lines.append(name)
    return "\n".join(lines)
