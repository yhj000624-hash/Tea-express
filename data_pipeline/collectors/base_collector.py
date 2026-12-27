from abc import ABC, abstractmethod
from typing import Any


class BaseCollector(ABC):
    """Common interface for Tea-Express data collectors."""

    @property
    @abstractmethod
    def provider(self) -> str:
        """Return the data source identifier."""
        pass

    @abstractmethod
    def collect(
        self,
        query: str
    ) -> list[dict[str, Any]]:
        """Collect search results from the data source."""
        pass