import os
import time
from typing import Any

import requests
from dotenv import load_dotenv

from data_pipeline.collectors.base_collector import BaseCollector


class GoogleCollector(BaseCollector):
    """Search places using Google Places API (New)."""

    BASE_URL = (
        "https://places.googleapis.com/v1/places:searchText"
    )

    FIELD_MASK = ",".join([
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.location",
        "places.primaryType",
        "places.businessStatus",
        "places.googleMapsUri",
        "nextPageToken"
    ])

    PAGE_SIZE = 20
    MAX_PAGES = 3

    REQUEST_TIMEOUT = 10
    MAX_RETRIES = 2
    MAX_REQUESTS = 9
    REQUEST_INTERVAL = 2.1

    RETRYABLE_STATUS_CODES = {
        500, 502, 503, 504
    }

    def __init__(self):
        load_dotenv()

        self.api_key = os.getenv("GOOGLE_MAPS_API_KEY")

        if not self.api_key:
            raise ValueError("Google Maps API key is missing.")

        self.request_count = 0

    @property
    def provider(self) -> str:
        return "google_maps"

    def _request_page(
        self,
        query: str,
        page_token: str | None = None
    ) -> dict[str, Any]:

        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": self.FIELD_MASK
        }

        body = {
            "textQuery": query,
            "pageSize": self.PAGE_SIZE,
            "languageCode": "ko",
            "regionCode": "KR"
        }

        if page_token:
            body["pageToken"] = page_token

        for attempt in range(self.MAX_RETRIES + 1):

            if self.request_count >= self.MAX_REQUESTS:
                raise RuntimeError("Request budget exceeded.")

            self.request_count += 1

            if self.request_count > 1:
                time.sleep(self.REQUEST_INTERVAL)

            try:
                response = requests.post(
                    self.BASE_URL,
                    headers=headers,
                    json=body,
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

            if not isinstance(data.get("places", []), list):
                raise ValueError("Invalid places field.")

            token = data.get("nextPageToken")

            if token is not None and not isinstance(token, str):
                raise ValueError("Invalid pagination token.")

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
        page_token = None
        seen_tokens = set()

        for _ in range(self.MAX_PAGES):

            data = self._request_page(
                query.strip(),
                page_token
            )

            places = data.get("places", [])
            results.extend(places)

            next_token = data.get("nextPageToken")

            if not next_token or not places:
                break

            if next_token in seen_tokens:
                raise RuntimeError(
                    "Repeated pagination token detected."
                )

            seen_tokens.add(next_token)
            page_token = next_token

        return results