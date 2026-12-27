import os
import time
from typing import Any

import requests
from dotenv import load_dotenv

from data_pipeline.collectors.base_collector import BaseCollector


class KakaoCollector(BaseCollector):
    """Search places using the Kakao Local REST API."""

    BASE_URL = (
        "https://dapi.kakao.com/v2/local/search/keyword.json"
    )

    PAGE_SIZE = 15
    MAX_PAGES = 3

    REQUEST_TIMEOUT = 10
    MAX_RETRIES = 2
    MAX_REQUESTS = 9
    REQUEST_INTERVAL = 0.5

    RETRYABLE_STATUS_CODES = {
        500, 502, 503, 504
    }

    def __init__(self):
        load_dotenv()

        self.api_key = os.getenv("KAKAO_REST_API_KEY")

        if not self.api_key:
            raise ValueError("Kakao REST API key is missing.")

        self.request_count = 0

    @property
    def provider(self) -> str:
        return "kakao_map"

    def _request_page(
        self,
        query: str,
        page: int
    ) -> dict[str, Any]:

        headers = {
            "Authorization": f"KakaoAK {self.api_key}"
        }

        params = {
            "query": query,
            "page": page,
            "size": self.PAGE_SIZE
        }

        for attempt in range(self.MAX_RETRIES + 1):

            if self.request_count >= self.MAX_REQUESTS:
                raise RuntimeError("Request budget exceeded.")

            self.request_count += 1

            if self.request_count > 1:
                time.sleep(self.REQUEST_INTERVAL)

            try:
                response = requests.get(
                    self.BASE_URL,
                    headers=headers,
                    params=params,
                    timeout=self.REQUEST_TIMEOUT
                )

            except (
                requests.Timeout,
                requests.ConnectionError
            ):
                if attempt == self.MAX_RETRIES:
                    raise

                time.sleep(2 ** attempt)
                continue

            if (
                response.status_code
                in self.RETRYABLE_STATUS_CODES
                and attempt < self.MAX_RETRIES
            ):
                time.sleep(2 ** attempt)
                continue

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict):
                raise ValueError("Invalid response format.")

            if not isinstance(data.get("documents"), list):
                raise ValueError("Invalid documents field.")

            if not isinstance(data.get("meta"), dict):
                raise ValueError("Invalid metadata field.")

            if not isinstance(data["meta"].get("is_end"), bool):
                raise ValueError("Invalid pagination metadata.")

            return data

        raise RuntimeError("Request failed.")

    def collect(
        self,
        query: str
    ) -> list[dict[str, Any]]:

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        self.request_count = 0

        results = []

        for page in range(1, self.MAX_PAGES + 1):

            data = self._request_page(query.strip(), page)

            documents = data["documents"]
            meta = data["meta"]

            results.extend(documents)

            if meta["is_end"] or not documents:
                break

        return results