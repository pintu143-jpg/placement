from abc import ABC, abstractmethod
from typing import List

from models.job import RawJob


class JobSourceAdapter(ABC):
    """Base interface for all recruitment platform and career page adapters."""

    name: str = "base"
    display_name: str = "Base Source"

    @abstractmethod
    async def fetch_jobs(self, keywords: List[str], country: str = "India") -> List[RawJob]:
        """Fetch recently posted jobs matching keywords/country."""
        raise NotImplementedError

    async def health_check(self) -> bool:
        """Verify basic connectivity to the source."""
        return True
