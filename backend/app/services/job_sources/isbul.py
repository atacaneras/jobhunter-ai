import httpx

from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
from app.services.job_sources.utils import parse_datetime


API_URL = "https://isbul.net/api/agent/jobs"
USER_AGENT = "JobHunterAI/0.1 (+https://github.com/atacaneras/jobhunter-ai)"
PAGE_SIZE = 25


def _infer_work_mode(*parts: str | None) -> str | None:
    text = " ".join(p for p in parts if p).casefold()
    if not text:
        return None
    if any(k in text for k in ("uzaktan", "remote")):
        if any(k in text for k in ("hibrit", "hybrid")):
            return "hybrid"
        return "remote"
    if any(k in text for k in ("hibrit", "hybrid")):
        return "hybrid"
    if any(k in text for k in ("iş yerinde", "is yerinde", "ofis", "yerinde")):
        return "onsite"
    return None


class IsbulSource(JobSource):
    name = "isbul"
    supports_full_sync = False
    full_sync_pages = 2

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client

    async def _fetch_detail(self, client: httpx.AsyncClient, slug: str) -> dict:
        try:
            response = await client.get(f"{API_URL}/{slug}")
            response.raise_for_status()
            payload = response.json()
            data = payload.get("data")
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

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

        results: list[JobCreate] = []
        seen_urls: set[str] = set()

        try:
            current_page = max(1, page)
            pages_fetched = 0
            last_page = current_page

            while True:
                params: dict[str, str | int] = {
                    "page": current_page,
                    "per_page": PAGE_SIZE,
                }
                q = (query or "").strip()
                if q:
                    params["q"] = q
                loc = (location or "").strip()
                if loc:
                    params["city"] = loc

                response = await client.get(API_URL, params=params)
                response.raise_for_status()
                payload = response.json()

                items = payload.get("data")
                if not isinstance(items, list):
                    raise ValueError("Invalid isbul API response.")

                meta = payload.get("meta") or {}
                last_page = int(meta.get("last_page") or current_page)
                pages_fetched += 1

                for item in items:
                    if not isinstance(item, dict):
                        continue
                    url = item.get("url")
                    slug = str(item.get("slug") or "").strip()
                    if not url or url in seen_urls:
                        continue

                    title = str(item.get("title") or "").strip()
                    company = str(item.get("company") or "").strip()
                    if not title or not company:
                        continue

                    city = str(item.get("city") or "").strip()
                    district = str(item.get("district") or "").strip()
                    location_text = ", ".join([p for p in [district, city] if p]) or city or None
                    work_type = str(item.get("work_type") or "").strip() or None
                    position = str(item.get("position") or "").strip()
                    sector = str(item.get("sector") or "").strip()

                    detail = await self._fetch_detail(client, slug) if slug else {}
                    description = str(detail.get("description") or "").strip() or None
                    work_model = _infer_work_mode(
                        work_type,
                        str(detail.get("work_type") or ""),
                        description,
                        title,
                    )

                    seen_urls.add(str(url))
                    results.append(
                        JobCreate(
                            source=self.name,
                            source_job_id=str(item.get("id")) if item.get("id") else slug or None,
                            title=title[:300],
                            company=company[:250],
                            location=location_text[:250] if location_text else None,
                            country="Turkey",
                            description=description,
                            work_mode=work_model,
                            employment_type=work_type[:100] if work_type else None,
                            application_url=str(url),
                            skills=[v for v in [position, sector] if v][:10],
                            published_at=parse_datetime(item.get("published_at")),
                            expires_at=parse_datetime(item.get("expires_at")),
                        )
                    )

                if not items or current_page >= last_page:
                    break
                if max_pages is not None and pages_fetched >= max_pages:
                    break
                current_page += 1
        finally:
            if owns_client:
                await client.aclose()

        return JobSearchResult(
            jobs=results,
            complete=current_page >= last_page,
        )
