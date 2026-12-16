import json
import logging
import time

from google import genai
from google.genai import types
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.cv_analysis import CVAnalysisResponse

logger = logging.getLogger(__name__)


def analyze_cv(cv_text: str) -> CVAnalysisResponse:
    if not settings.gemini_api_key:
        raise ValueError("Gemini API key is not configured.")

    if not cv_text.strip():
        raise ValueError("There is no extracted CV text to analyze.")

    client = genai.Client(api_key=settings.gemini_api_key)

    prompt = f"""
You are a professional CV and career information extraction system.

Analyze the CV below and return structured information as JSON.

IMPORTANT RULES:
- Support every profession, not only technology jobs.
- Extract only information supported by the CV.
- Never invent companies, dates, degrees, skills or experience.
- Use null when a single value cannot be determined.
- Use empty arrays when information is unavailable.
- Do not assume the candidate's desired job titles from their current title.
- Suggested job titles should be realistic based on documented experience.
- Keep skills specific and avoid generic soft-skill inflation.
- Preserve the meaning of the original CV.
- Estimate total experience only when dates provide enough evidence.
- If dates overlap, do not double-count overlapping periods.
- Put uncertain or missing information in missing_or_unclear_information.
- Write free-text values in the same language as the CV.
  If the CV is mostly English, write in English. If mostly Turkish, write in Turkish.
  Do not translate the CV into another language.
  Keep proper names, company names, job titles, and skill names as they appear in the CV.
- Return valid JSON only.

Expected JSON structure:
{{
  "full_name": null,
  "headline": null,
  "professional_summary": null,
  "experience_level": null,
  "total_experience_years": null,
  "skills": [],
  "suggested_job_titles": [],
  "languages": [
    {{
      "language": "",
      "proficiency": null
    }}
  ],
  "work_experience": [
    {{
      "job_title": null,
      "company": null,
      "location": null,
      "start_date": null,
      "end_date": null,
      "description": []
    }}
  ],
  "education": [
    {{
      "institution": null,
      "degree": null,
      "field_of_study": null,
      "start_date": null,
      "end_date": null
    }}
  ],
  "certifications": [],
  "missing_or_unclear_information": []
}}

CV TEXT:
<cv>
{cv_text[:30000]}
</cv>
"""

    last_error: Exception | None = None
    backoffs = [2, 5]

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )

            if not response.text:
                raise ValueError("The AI provider returned an empty response.")

            try:
                data = json.loads(response.text)
                return CVAnalysisResponse.model_validate(data)
            except (json.JSONDecodeError, ValidationError) as exc:
                raise ValueError(
                    "The AI returned an invalid analysis result."
                ) from exc
        except ValueError:
            raise
        except Exception as exc:
            # Gecici saglayici hatalari (ozellikle 429 kota siniri) icin
            # artan beklemeyle yeniden dene; hatayi log'a yaz ki 502'nin
            # gercek sebebi (kota/mi gecersiz anahtar) gorulebilsin.
            last_error = exc
            logger.warning(
                "Gemini analysis attempt %s failed: %s: %s",
                attempt + 1,
                type(exc).__name__,
                exc,
            )
            if attempt < len(backoffs):
                time.sleep(backoffs[attempt])

    raise last_error  # type: ignore[misc]
