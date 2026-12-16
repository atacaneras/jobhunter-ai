import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import clean_html, parse_datetime

API_BASE = "https://api.ashbyhq.com/posting-api/job-board"
USER_AGENT = "JobHunterAI/0.1 (+https://github.com/atacaneras/jobhunter-ai)"
DESCRIPTION_MAX_LENGTH = 30_000

# Dogrulanmis Ashby slug'lari (board bosalir/kapanirsa sessizce atlanir).
BOARDS = [
    "linear",
    "ramp",
    "notion",
    "attio",
    "mercury",
    "vercel",
    "deel",
]

EMPLOYMENT_TYPES = {
    "FullTime": "Full-time",
    "PartTime": "Part-time",
    "Contract": "Contract",
    "Temporary": "Temporary",
    "Internship": "Internship",
}


def classify_work_mode(job: dict) -> str:
    workplace = str(job.get("workplaceType") or "").casefold()
    if workplace == "remote":
        return "remote"
    if workplace == "hybrid":
        return "hybrid"
    if workplace in ("on-site", "onsite", "on site", "in-office"):
        return "onsite"
    if job.get("isRemote"):
        return "remote"
    return "onsite"


def _location_text(job: dict) -> str:
    parts = []
    location = str(job.get("location") or "").strip()
    if location:
        parts.append(location)
    for entry in job.get("secondaryLocations") or []:
        if isinstance(entry, dict):
            name = str(entry.get("name") or "").strip()
        else:
            name = str(entry or "").strip()
        if name and name not in parts:
            parts.append(name)
    return ", ".join(parts)[:250]


class AshbySource(JobSource):
    name = "ashby"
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
                        f"{API_BASE}/{board}",
                        params={"includeCompensation": "false"},
                    )
                    response.raise_for_status()
                except Exception as exc:
                    last_error = exc
                    continue

                payload = response.json()
                items = payload.get("jobs")

                if not isinstance(items, list):
                    continue

                fetched_boards += 1

                for item in items:
                    if item.get("isListed") is False:
                        continue

                    application_url = item.get("applyUrl") or item.get("jobUrl")

                    if not application_url or application_url in seen_urls:
                        continue

                    title = str(item.get("title") or "").strip()
                    company = board[:1].upper() + board[1:]
                    job_location = _location_text(item)
                    department = str(
                        item.get("department") or item.get("departmentName") or ""
                    ).strip()
                    skills = [department] if department else []
                    raw_description = item.get("descriptionHtml") or item.get(
                        "descriptionPlain"
                    )
                    description = (
                        clean_html(str(raw_description))[:DESCRIPTION_MAX_LENGTH]
                        if raw_description
                        else None
                    )
                    employment_type = EMPLOYMENT_TYPES.get(
                        str(item.get("employmentType") or "")
                    ) or (
                        str(item.get("employmentType"))[:100]
                        if item.get("employmentType")
                        else None
                    )

                    searchable_text = " ".join(
                        [title, company, job_location, department, description or ""]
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
                            work_mode=classify_work_mode(item),
                            employment_type=employment_type,
                            application_url=application_url,
                            skills=skills,
                            published_at=parse_datetime(item.get("publishedAt")),
                        )
                    )

            if fetched_boards == 0 and last_error is not None:
                raise last_error
        finally:
            if owns_client:
                await client.aclose()

        return JobSearchResult(jobs=results, complete=True)
