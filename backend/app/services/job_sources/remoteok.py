import asyncio

import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import clean_html, parse_datetime, to_int


API_URL = "https://remoteok.com/api"
USER_AGENT = "JobHunterAI/0.1 (+https://github.com/atacaneras/jobhunter-ai)"


class RemoteOKSource(JobSource):
    name = "remoteok"
    supports_full_sync = False

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client

    async def _fetch(self) -> list:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=30.0,
            headers={"User-Agent": USER_AGENT},
        )

        try:
            for attempt in range(3):
                response = await client.get(API_URL)

                if response.status_code == 429 and attempt < 2:
                    await asyncio.sleep(30 * (attempt + 1))
                    continue

                response.raise_for_status()
                payload = response.json()
                break
        finally:
            if owns_client:
                await client.aclose()

        if not isinstance(payload, list):
            raise ValueError("Invalid RemoteOK API response.")

        return payload

    async def search(
        self,
        query: str,
        location: str | None = None,
        page: int = 1,
        max_pages: int | None = None,
    ) -> JobSearchResult:
        payload = await self._fetch()

        results = []
        seen_urls = set()
        limit = 100 if max_pages is not None else None

        for item in payload:
            if not isinstance(item, dict) or not item.get("position"):
                continue

            application_url = item.get("url") or item.get("apply_url")

            if not application_url or application_url in seen_urls:
                continue

            title = str(item.get("position") or "").strip()
            company = str(item.get("company") or "").strip()
            job_location = str(item.get("location") or "").strip()
            tags = [
                str(tag).strip()
                for tag in (item.get("tags") or [])
                if str(tag).strip()
            ]
            description = clean_html(item.get("description"))

            searchable_text = " ".join([
                title,
                company,
                job_location,
                " ".join(tags),
                description or "",
            ]).casefold()

            if query and query.strip().casefold() not in searchable_text:
                continue

            if location and location.strip().casefold() not in job_location.casefold():
                continue

            seen_urls.add(application_url)

            results.append(
                JobCreate(
                    source=self.name,
                    source_job_id=(
                        str(item.get("id")) if item.get("id") else item.get("slug")
                    ),
                    title=title,
                    company=company,
                    location=job_location or None,
                    description=description,
                    work_mode="remote",
                    salary_min=to_int(item.get("salary_min")),
                    salary_max=to_int(item.get("salary_max")),
                    salary_currency="USD" if item.get("salary_min") else None,
                    application_url=application_url,
                    skills=tags,
                    published_at=parse_datetime(item.get("date")),
                )
            )

            if limit is not None and len(results) >= limit:
                break

        return JobSearchResult(jobs=results, complete=True)
