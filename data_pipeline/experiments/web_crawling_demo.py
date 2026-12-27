import requests

from bs4 import BeautifulSoup
from urllib.robotparser import RobotFileParser

URL = (
    "https://korean.visitseoul.net"
    "/attractions/지대방/KOP013751"
)

ROBOTS_URL = (
    "https://korean.visitseoul.net/robots.txt"
)

USER_AGENT = "Tea-Express-Research/1.0"

headers = {
    "User-Agent": USER_AGENT
}

# 1. robots.txt 확인
robots_response = requests.get(
    ROBOTS_URL,
    headers=headers,
    timeout=10
)

robots_response.raise_for_status()

robots = RobotFileParser()
robots.parse(robots_response.text.splitlines())

if not robots.can_fetch(USER_AGENT, URL):
    raise PermissionError("Crawling is not allowed.")

print("Robots check: passed")

# 2. HTML 수집
response = requests.get(
    URL,
    headers=headers,
    timeout=10
)

response.raise_for_status()

print("HTTP status:", response.status_code)

# 3. HTML Parsing
soup = BeautifulSoup(
    response.content,
    "html.parser"
)

# 4. 매장명 추출
title = soup.select_one("h2.h2")

print(
    "Store name:",
    title.get_text(strip=True)
    if title else None
)

# 5. 상세 정보 추출
details = {}

for dt in soup.select("dt"):

    dd = dt.find_next_sibling("dd")

    if dd:
        key = dt.get_text(" ", strip=True)
        value = dd.get_text(" ", strip=True)

        details[key] = value

print("\n=== Extracted Information ===")

for key in [
    "주소",
    "전화번호",
    "이용시간",
    "휴무일",
    "대표메뉴"
]:
    print(f"{key}: {details.get(key)}")