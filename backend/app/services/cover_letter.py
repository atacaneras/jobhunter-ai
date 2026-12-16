"""Ilana ozel on yazi taslagi: profil + ilan eslesmesinden Turkce metin uretir."""

from app.models.job import Job
from app.models.profile import UserProfile


def build_cover_letter(profile: UserProfile, job: Job, match_data: dict) -> str:
    name = (profile.full_name or "").strip() or "Aday"
    headline = (profile.headline or "").strip()
    summary = (profile.summary or "").strip()
    matched_skills = [
        str(skill).strip()
        for skill in (match_data.get("matched_skills") or [])
        if str(skill).strip()
    ][:5]

    lines = [f"{job.company} İnsan Kaynakları Ekibine,", ""]
    lines.append(
        f"Merhaba, ben {name}."
        + (f" {headline} olarak çalışıyorum." if headline else "")
    )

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
