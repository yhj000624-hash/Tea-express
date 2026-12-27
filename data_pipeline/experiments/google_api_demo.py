import os

import requests
from dotenv import load_dotenv


# 1. Load API key
load_dotenv()

api_key = os.getenv("GOOGLE_MAPS_API_KEY")

if not api_key:
    raise ValueError("Google Maps API key is missing.")


# 2. Define API endpoint
url = "https://places.googleapis.com/v1/places:searchText"


# 3. Define requested fields
field_mask = ",".join([
    "places.id",
    "places.displayName",
    "places.formattedAddress",
    "places.location",
    "places.primaryType",
    "places.businessStatus",
    "places.googleMapsUri",
    "nextPageToken"
])


# 4. Set request headers
headers = {
    "Content-Type": "application/json",
    "X-Goog-Api-Key": api_key,
    "X-Goog-FieldMask": field_mask
}


# 5. Define JSON request body
body = {
    "textQuery": "서울 종로구 찻집",
    "pageSize": 5,
    "languageCode": "ko",
    "regionCode": "KR"
}


# 6. Send HTTP POST request
response = requests.post(
    url,
    headers=headers,
    json=body,
    timeout=10
)


# 7. Check HTTP status
print("Status code:", response.status_code)

response.raise_for_status()


# 8. Parse JSON response
data = response.json()

places = data.get("places", [])


# 9. Inspect response structure
print("Response keys:", list(data.keys()))
print("Number of places:", len(places))

if places:
    print("Place fields:", list(places[0].keys()))


# 10. Check pagination
print("Has next page:", bool(data.get("nextPageToken")))