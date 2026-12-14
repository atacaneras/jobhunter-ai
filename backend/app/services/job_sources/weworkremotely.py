import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import clean_html


API_URL = "https://weworkremotely.com/remote-jobs.rss"
USER_AGENT = "JobHunterAI/0.1 (+https://github.com/atacaneras/jobhunter-ai)"


def parse_rfc822(value: str | None):
    if not value:
        return None
    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None


class WeWorkRemotelySource(JobSource):
    name = "weworkremotely"
    supports_full_sync = False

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
            follow_redirects=True,
        )

        try:
            response = await client.get(API_URL)
            response.raise_for_status()
            feed_text = response.text
        finally:
            if owns_client:
                await client.aclose()

        try:
            root = ET.fromstring(feed_text)
        except ET.ParseError as exc:
            raise ValueError("Invalid We Work Remotely RSS response.") from exc

        items = root.findall("./channel/item")

        if items is None:
            raise ValueError("Invalid We Work Remotely RSS response.")

        results = []
        seen_urls = set()

        for item in items:
            link = (item.findtext("link") or "").strip()
            application_url = link.split("?")[0] if link else ""

            if not application_url or application_url in seen_urls:
                continue

            raw_title = (item.findtext("title") or "").strip()
            company = ""
            title = raw_title

            if ": " in raw_title:
                company, title = raw_title.split(": ", 1)
                company = company.strip()
                title = title.strip()

            job_location = (item.findtext("region") or "").strip()
            category = (item.findtext("category") or "").strip()
            skills = [category] if category else []
            description = clean_html(item.findtext("description"))
            guid = (item.findtext("guid") or "").strip()
            source_job_id = application_url.rstrip("/").rsplit("/", 1)[-1] or guid or None

            searchable_text = " ".join(
                [
                    title,
                    company,
                    job_location,
                    category,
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
                    source_job_id=source_job_id,
                    title=title,
                    company=company,
                    location=job_location or None,
                    description=description,
                    work_mode="remote",
                    application_url=application_url,
                    skills=skills,
                    published_at=parse_rfc822(item.findtext("pubDate")),
                )
            )

        return JobSearchResult(jobs=results, complete=True)
