import os
import requests

from dotenv import load_dotenv

# 1. Load API key
load_dotenv()

api_key = os.getenv("KAKAO_REST_API_KEY")

if not api_key:
    raise ValueError("Kakao REST API key is missing.")

# 2. Define API endpoint
url = "https://dapi.kakao.com/v2/local/search/keyword.json"

# 3. Set authentication header
headers = {
    "Authorization": f"KakaoAK {api_key}"
}

# 4. Set search parameters
params = {
    "query": "서울 종로구 찻집",
    "page": 1,
    "size": 5
}

# 5. Send HTTP request
response = requests.get(
    url,
    headers=headers,
    params=params,
    timeout=10
)

# 6. Check response status
print("Status code:", response.status_code)

response.raise_for_status()

# 7. Parse JSON response
data = response.json()

# 8. Inspect response structure
print("Response keys:", list(data.keys()))
print("Metadata keys:", list(data["meta"].keys()))
print("Number of places:", len(data["documents"]))

if data["documents"]:
    print("Place fields:", list(data["documents"][0].keys()))

# 9. Inspect pagination metadata

meta = data["meta"]

print("\n--- Pagination Metadata ---")

print("Total count:", meta["total_count"])
print("Pageable count:", meta["pageable_count"])
print("Is end:", meta["is_end"])