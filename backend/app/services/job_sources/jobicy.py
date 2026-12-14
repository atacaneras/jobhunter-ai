import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import clean_html, parse_datetime


API_URL = "https://jobicy.com/api/v2/remote-jobs"
USER_AGENT = "JobHunterAI/0.1 (+https://github.com/atacaneras/jobhunter-ai)"
PAGE_SIZE = 20


def _as_text(value) -> str:
    if isinstance(value, list):
        return ", ".join(str(item).strip() for item in value if str(item).strip())
    return str(value or "").strip()


def _as_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = _as_text(value)
    return [text] if text else []


class JobicySource(JobSource):
    name = "jobicy"
    supports_full_sync = False
    full_sync_pages = 3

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
        cursor = None
        pages_fetched = 0
        complete = False

        try:
            while True:
                params: dict = {"count": PAGE_SIZE}
                if cursor:
                    params["cursor"] = cursor

                response = await client.get(API_URL, params=params)
                response.raise_for_status()

                payload = response.json()
                items = payload.get("jobs")

                if not isinstance(items, list):
                    raise ValueError("Invalid Jobicy API response.")

                pages_fetched += 1

                for item in items:
                    application_url = item.get("url")

                    if not application_url or application_url in seen_urls:
                        continue

                    title = str(item.get("jobTitle") or "").strip()
                    company = str(item.get("companyName") or "").strip()
                    job_location = _as_text(item.get("jobGeo"))
                    industries = _as_list(item.get("jobIndustry"))
                    types = _as_list(item.get("jobType"))
                    description = clean_html(
                        item.get("jobDescription") or item.get("jobExcerpt")
                    )

                    searchable_text = " ".join(
                        [
                            title,
                            company,
                            job_location,
                            " ".join(industries),
                            description or "",
                        ]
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
                                else item.get("jobSlug")
                            ),
                            title=title,
                            company=company,
                            location=job_location or None,
                            description=description,
                            work_mode="remote",
                            employment_type=types[0][:100] if types else None,
                            experience_level=(
                                str(item.get("jobLevel"))[:100]
                                if item.get("jobLevel")
                                else None
                            ),
                            application_url=application_url,
                            skills=industries,
                            published_at=parse_datetime(item.get("pubDate")),
                        )
                    )

                if not payload.get("hasMore"):
                    complete = True
                    break

                cursor = payload.get("nextCursor")

                if not cursor:
                    complete = True
                    break

                if max_pages is not None and pages_fetched >= max_pages:
                    break
        finally:
            if owns_client:
                await client.aclose()

        return JobSearchResult(jobs=results, complete=complete)
