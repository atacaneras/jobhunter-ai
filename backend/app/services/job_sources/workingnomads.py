import re

import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import clean_html, parse_datetime

API_URL = "https://www.workingnomads.com/api/exposed_jobs/"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def _as_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value or "").strip()
    if not text:
        return []
    return [part.strip() for part in text.split(",") if part.strip()]


def _source_job_id(url: str) -> str:
    match = re.search(r"/(\d+)/?$", url)
    return match.group(1) if match else url


class WorkingNomadsSource(JobSource):
    name = "workingnomads"
    supports_full_sync = False
    full_sync_pages = 1

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client

    async def search(
        self,
        query: str,
        location: str | None = None,
        page: int = 1,
        max_pages: int | None = None,
    ) -> JobSearchResult:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=30.0,
            headers={"User-Agent": USER_AGENT},
        )

        results = []
        seen_urls = set()

        try:
            response = await client.get(API_URL)
            response.raise_for_status()

            payload = response.json()

            if not isinstance(payload, list):
                raise ValueError("Invalid Working Nomads API response.")

            for item in payload:
                application_url = item.get("url")

                if not application_url or application_url in seen_urls:
                    continue

                title = str(item.get("title") or "").strip()
                company = str(item.get("company_name") or "").strip()
                job_location = str(item.get("location") or "").strip()
                category = str(item.get("category_name") or "").strip()
                skills = _as_list(item.get("tags"))
                if category and category not in skills:
                    skills.append(category)
                description = clean_html(item.get("description"))

                searchable_text = " ".join(
                    [title, company, job_location, " ".join(skills), description or ""]
                ).casefold()

                if query and query.strip().casefold() not in searchable_text:
                    continue

                if location and location.strip().casefold() not in job_location.casefold():
                    continue

                seen_urls.add(application_url)

                results.append(
                    JobCreate(
                        source=self.name,
                        source_job_id=_source_job_id(str(application_url)),
                        title=title,
                        company=company,
                        location=job_location or None,
                        description=description,
                        work_mode="remote",
                        application_url=application_url,
                        skills=skills,
                        published_at=parse_datetime(item.get("pub_date")),
                    )
                )
        finally:
            if owns_client:
                await client.aclose()

        return JobSearchResult(jobs=results, complete=True)
