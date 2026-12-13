from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.schemas.job import JobCreate


@dataclass
class JobSearchResult:
    jobs: list[JobCreate]
    complete: bool


class JobSource(ABC):
    name: str

    @abstractmethod
    async def search(
        self,
        query: str,
        location: str | None = None,
        page: int = 1,
        max_pages: int | None = None,
    ) -> JobSearchResult:
        raise NotImplementedError
