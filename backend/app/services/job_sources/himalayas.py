import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import clean_html, parse_datetime, to_int


API_URL = "https://himalayas.app/jobs/api"
USER_AGENT = "JobHunterAI/0.1 (+https://github.com/atacaneras/jobhunter-ai)"
PAGE_SIZE = 20


class HimalayasSource(JobSource):
    name = "himalayas"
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

        try:
            offset = (page - 1) * PAGE_SIZE
            pages_fetched = 0
            total_count = None

            while True:
                response = await client.get(
                    API_URL,
                    params={"limit": PAGE_SIZE, "offset": offset},
                )
                response.raise_for_status()

                payload = response.json()
                items = payload.get("jobs")

                if not isinstance(items, list):
                    raise ValueError("Invalid Himalayas API response.")

                total_count = payload.get("totalCount") or 0
                pages_fetched += 1

                for item in items:
                    application_url = item.get("applicationLink")

                    if not application_url or application_url in seen_urls:
                        continue

                    title = str(item.get("title") or "").strip()
                    company = str(item.get("companyName") or "").strip()
                    locations = [
                        str(value).strip()
                        for value in (item.get("locationRestrictions") or [])
                        if str(value).strip()
                    ]
                    job_location = ", ".join(locations)[:250].rstrip(", ")
                    categories = [
                        str(value).strip()
                        for value in (item.get("categories") or [])
                        if str(value).strip()
                    ]
                    description = clean_html(item.get("description"))

                    searchable_text = " ".join([
                        title,
                        company,
                        job_location,
                        " ".join(categories),
                        description or "",
                    ]).casefold()

                    if query and query.strip().casefold() not in searchable_text:
                        continue

                    if location and location.strip().casefold() not in job_location.casefold():
                        continue

                    seen_urls.add(application_url)
                    salary_period = str(item.get("salaryPeriod") or "").casefold()
                    yearly_salary = salary_period in ("", "year", "yearly", "annual")

                    results.append(
                        JobCreate(
                            source=self.name,
                            source_job_id=(
                                str(item.get("guid")) if item.get("guid") else None
                            ),
                            title=title,
                            company=company,
                            location=job_location or None,
                            description=description,
                            work_mode="remote",
                            employment_type=(
                                str(item.get("employmentType"))[:100]
                                if item.get("employmentType")
                                else None
                            ),
                            salary_min=(to_int(item.get("minSalary")) if yearly_salary else None),
                            salary_max=(to_int(item.get("maxSalary")) if yearly_salary else None),
                            salary_currency=item.get("currency") or None,
                            application_url=application_url,
                            skills=categories,
                            published_at=parse_datetime(item.get("pubDate")),
                        )
                    )

                offset += PAGE_SIZE

                if not items or offset >= total_count:
                    break

                if max_pages is not None and pages_fetched >= max_pages:
                    break
        finally:
            if owns_client:
                await client.aclose()

        return JobSearchResult(
            jobs=results,
            complete=total_count is not None and offset >= total_count,
        )
