import html

import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import clean_html, parse_datetime

API_BASE = "https://boards-api.greenhouse.io/v1/boards"
USER_AGENT = "JobHunterAI/0.1 (+https://github.com/atacaneras/jobhunter-ai)"
DESCRIPTION_MAX_LENGTH = 30_000

# Dogrulanmis Greenhouse slug'lari (board kapatilirsa sessizce atlanir).
BOARDS = [
    "stripe",
    "figma",
    "airbnb",
    "coinbase",
    "duolingo",
    "datadog",
    "cloudflare",
    "discord",
    "reddit",
    "pinterest",
    "lyft",
]


def classify_work_mode(location: str) -> str:
    lowered = location.casefold()
    if "remote" in lowered:
        return "remote"
    if "hybrid" in lowered:
        return "hybrid"
    return "onsite"


class GreenhouseSource(JobSource):
    name = "greenhouse"
    supports_full_sync = False
    full_sync_pages = 1

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        boards: list[str] | None = None,
    ):
        self._client = client
        self._boards = boards if boards is not None else BOARDS

    async def search(
        self,
        query: str,
        location: str | None = None,
        page: int = 1,
        max_pages: int | None = None,
    ) -> JobSearchResult:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=60.0,
            headers={"User-Agent": USER_AGENT},
        )

        results = []
        seen_urls = set()
        fetched_boards = 0
        last_error: Exception | None = None

        try:
            for board in self._boards:
                try:
                    response = await client.get(
                        f"{API_BASE}/{board}/jobs",
                        params={"content": "true"},
                    )
                    response.raise_for_status()
                except Exception as exc:  # pano kapali/tasinmis olabilir
                    last_error = exc
                    continue

                payload = response.json()
                items = payload.get("jobs")

                if not isinstance(items, list):
                    continue

                fetched_boards += 1

                for item in items:
                    application_url = item.get("absolute_url")

                    if not application_url or application_url in seen_urls:
                        continue

                    title = str(item.get("title") or "").strip()
                    company = str(
                        item.get("company_name") or board
                    ).strip()
                    location_info = item.get("location") or {}
                    job_location = str(location_info.get("name") or "").strip()[:250]
                    raw_content = item.get("content")
                    description = (
                        clean_html(html.unescape(str(raw_content)))[:DESCRIPTION_MAX_LENGTH]
                        if raw_content
                        else None
                    )

                    searchable_text = " ".join(
                        [title, company, job_location, description or ""]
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
                            work_mode=classify_work_mode(job_location),
                            application_url=application_url,
                            published_at=parse_datetime(item.get("first_published")),
                        )
                    )

            if fetched_boards == 0 and last_error is not None:
                raise last_error
        finally:
            if owns_client:
                await client.aclose()

        return JobSearchResult(jobs=results, complete=True)
