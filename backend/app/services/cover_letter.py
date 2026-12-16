"""Ilana ozel on yazi taslagi: profil + ilan eslesmesinden metin uretir."""

from app.models.job import Job
from app.models.profile import UserProfile


def build_cover_letter(
    profile: UserProfile, job: Job, match_data: dict, language: str = "en"
) -> str:
    name = (profile.full_name or "").strip() or ("Candidate" if language == "en" else "Aday")
    headline = (profile.headline or "").strip()
    summary = (profile.summary or "").strip()
    matched_skills = [
        str(skill).strip()
        for skill in (match_data.get("matched_skills") or [])
        if str(skill).strip()
    ][:5]

    if language == "en":
        return _build_english(name, headline, summary, matched_skills, job)
    return _build_turkish(name, headline, summary, matched_skills, job)


def _build_english(
    name: str, headline: str, summary: str, matched_skills: list[str], job: Job
) -> str:
    lines = [f"Dear {job.company} Hiring Team,", ""]
    intro = f"My name is {name}."
    if headline:
        intro += f" I work as a {headline}."
    lines.append(intro)

    if summary:
        if not summary.endswith((".", "!", "?")):
            summary += "."
        lines.append(summary)

    if matched_skills:
        lines.append(
            f"My experience aligns well with what you are looking for, especially in "
            f"{', '.join(matched_skills)}. I would welcome the opportunity to bring this "
            f"background to the {job.title} role at {job.company}."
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
    name: str, headline: str, summary: str, matched_skills: list[str], job: Job
) -> str:
    lines = [f"{job.company} İnsan Kaynakları Ekibine,", ""]
    intro = f"Merhaba, ben {name}."
    if headline:
        intro += f" {headline} olarak çalışıyorum."
    lines.append(intro)

    if summary:
        if not summary.endswith((".", "!", "?")):
            summary += "."
        lines.append(summary)

    if matched_skills:
        lines.append(
            f"İlanınızda aranan niteliklerle örtüşen güçlü yönlerim arasında "
            f"{', '.join(matched_skills)} yer alıyor. Bu deneyimi "
            f"{job.title} rolünde {job.company} bünyesinde değerlendirmekten "
            f"memnuniyet duyarım."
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
