import re

import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import clean_html, parse_datetime, to_int

API_URL = "https://remotive.com/api/remote-jobs"
USER_AGENT = "JobHunterAI/0.1 (+https://github.com/atacaneras/jobhunter-ai)"
PAGE_SIZE = 100


def _parse_salary(value) -> tuple[int | None, int | None, str | None]:
    text = str(value or "")
    numbers = [
        to_int(match.replace(",", ""))
        for match in re.findall(r"[\d][\d,]*", text)
    ]
    numbers = [number for number in numbers if number]
    if len(numbers) >= 2:
        return min(numbers), max(numbers), ("USD" if "$" in text else None)
    if len(numbers) == 1:
        return numbers[0], numbers[0], ("USD" if "$" in text else None)
    return None, None, None


class RemotiveSource(JobSource):
    name = "remotive"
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
        complete = False

        try:
            response = await client.get(API_URL, params={"limit": PAGE_SIZE})
            response.raise_for_status()

            payload = response.json()
            items = payload.get("jobs")

            if not isinstance(items, list):
                raise ValueError("Invalid Remotive API response.")

            complete = len(items) < PAGE_SIZE

            for item in items:
                application_url = item.get("url")

                if not application_url or application_url in seen_urls:
                    continue

                title = str(item.get("title") or "").strip()
                company = str(item.get("company_name") or "").strip()
                job_location = str(
                    item.get("candidate_required_location") or ""
                ).strip()
                tags = item.get("tags")
                skills = (
                    [str(tag).strip() for tag in tags if str(tag).strip()]
                    if isinstance(tags, list)
                    else []
                )
                description = clean_html(item.get("description"))
                salary_min, salary_max, salary_currency = _parse_salary(
                    item.get("salary")
                )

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
                        source_job_id=(
                            str(item.get("id"))
                            if item.get("id") is not None
                            else application_url
                        ),
                        title=title,
                        company=company,
                        location=job_location or None,
                        description=description,
                        work_mode="remote",
                        employment_type=(
                            str(item.get("job_type")).replace("_", " ")[:100]
                            if item.get("job_type")
                            else None
                        ),
                        application_url=application_url,
                        skills=skills,
                        salary_min=salary_min,
                        salary_max=salary_max,
                        salary_currency=salary_currency,
                        published_at=parse_datetime(item.get("publication_date")),
                    )
                )
        finally:
            if owns_client:
                await client.aclose()

        return JobSearchResult(jobs=results, complete=complete)
