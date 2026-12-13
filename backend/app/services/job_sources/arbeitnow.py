import asyncio
from datetime import datetime, timezone
from html.parser import HTMLParser

import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource


API_URL = "https://www.arbeitnow.com/api/job-board-api"


class HTMLTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        text = " ".join(data.split())
        if text:
            self.parts.append(text)

    def get_text(self):
        return " ".join(self.parts)


def clean_html(value: str | None) -> str | None:
    if not value:
        return None

    parser = HTMLTextParser()
    parser.feed(value)
    parser.close()

    result = parser.get_text()
    return result or None


class ArbeitnowSource(JobSource):
    name = "arbeitnow"

    async def search(
        self,
        query: str,
        location: str | None = None,
        page: int = 1,
        max_pages: int | None = None,
    ) -> JobSearchResult:
        results = []
        seen_urls = set()

        async with httpx.AsyncClient(timeout=30.0) as client:
            next_url = API_URL
            visited_pages = {API_URL}
            params = {"page": page}
            pages_fetched = 0

            while next_url:
                response = None

                for attempt in range(4):
                    response = await client.get(
                        next_url,
                        params=params,
                    )

                    if response.status_code == 429:
                        if attempt == 3:
                            response.raise_for_status()

                        retry_after = response.headers.get("Retry-After")

                        try:
                            wait_seconds = (
                                int(retry_after)
                                if retry_after
                                else 60 * (attempt + 1)
                            )
                        except ValueError:
                            wait_seconds = 60 * (attempt + 1)

                        await asyncio.sleep(min(wait_seconds, 300))
                        continue

                    response.raise_for_status()
                    break

                if response is None or response.is_error:
                    raise RuntimeError("Arbeitnow request failed.")

                payload = response.json()
                items = payload.get("data")

                if not isinstance(items, list):
                    raise ValueError("Invalid Arbeitnow API response.")

                pages_fetched += 1

                for item in items:
                    application_url = item.get("url")

                    if not application_url or application_url in seen_urls:
                        continue

                    seen_urls.add(application_url)

                    title = item.get("title") or ""
                    company = item.get("company_name") or ""
                    job_location = item.get("location") or ""
                    tags = item.get("tags") or []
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

                    if (
                        location
                        and location.strip().casefold()
                        not in job_location.casefold()
                    ):
                        continue

                    created_at = item.get("created_at")
                    published_at = None

                    if created_at:
                        published_at = datetime.fromtimestamp(
                            int(created_at),
                            tz=timezone.utc,
                        )

                    results.append(
                        JobCreate(
                            source=self.name,
                            source_job_id=item.get("slug"),
                            title=title,
                            company=company,
                            location=job_location or None,
                            description=description,
                            work_mode=(
                                "remote" if item.get("remote") else None
                            ),
                            employment_type=(
                                ", ".join(item.get("job_types") or [])[:100]
                                or None
                            ),
                            application_url=application_url,
                            skills=tags,
                            published_at=published_at,
                        )
                    )

                links = payload.get("links")

                if not isinstance(links, dict) or "next" not in links:
                    raise ValueError(
                        "Arbeitnow API pagination information is missing."
                    )

                next_url = links["next"]

                if next_url is not None and not isinstance(next_url, str):
                    raise ValueError(
                        "Arbeitnow API returned an invalid next-page URL."
                    )

                if max_pages is not None and pages_fetched >= max_pages:
                    return JobSearchResult(
                        jobs=results,
                        complete=next_url is None,
                    )

                params = None

                if next_url:
                    if next_url in visited_pages:
                        raise ValueError(
                            "Arbeitnow API returned a repeated pagination URL."
                        )

                    visited_pages.add(next_url)
                    await asyncio.sleep(1)

        return JobSearchResult(
            jobs=results,
            complete=True,
        )
