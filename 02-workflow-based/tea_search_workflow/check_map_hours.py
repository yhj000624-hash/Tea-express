import argparse
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

API_BASE = "https://places.googleapis.com/v1"


# API 키나 응답 원문이 오류 메시지에 노출되지 않게 처리
def request_google(path, field_mask, payload=None):
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not api_key:
        raise ValueError(".env에 GOOGLE_MAPS_API_KEY가 필요합니다.")

    body = (
        json.dumps(payload).encode("utf-8")
        if payload is not None
        else None
    )

    request = Request(
        API_BASE + path,
        data=body,
        headers={
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": field_mask,
            "Content-Type": "application/json",
        },
        method="POST" if payload is not None else "GET",
    )

    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(
            f"Google API 요청 실패: HTTP {error.code}. "
            "API 활성화·키 제한·결제 설정·할당량을 확인하세요."
        ) from None
    except URLError:
        raise RuntimeError(
            "Google API에 연결하지 못했습니다."
        ) from None


# 후보 이름과 주소를 함께 검색해 동명이점 혼동을 down
def build_query(candidate):
    name = candidate.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("후보 이름이 필요합니다.")

    address = candidate.get("address")
    if isinstance(address, str) and address.strip():
        return f"{name.strip()} {address.strip()}"

    regions = list(dict.fromkeys(
        item["region"]
        for item in candidate.get("discovered_by", [])
        if isinstance(item, dict)
        and isinstance(item.get("region"), str)
        and item["region"].strip()
    ))

    return " ".join([name.strip(), *regions])


# 이름과 주소만 먼저 가져옴
# 요청 :  Search Pro에 해당
def search_places(query):
    data = request_google(
        "/places:searchText",
        "places.id,places.displayName,places.formattedAddress",
        payload={
            "textQuery": query,
            "languageCode": "ko",
            "regionCode": "KR",
            "pageSize": 5,
        },
    )
    return data.get("places", [])


# 선택한 지점 한 곳의 정규 영업시간만 조회
# regularOpeningHours를 요청하므로 Place Details Enterprise
def get_hours(place_id):
    return request_google(
        f"/places/{quote(place_id, safe='')}?languageCode=ko",
        (
            "id,displayName,formattedAddress,"
            "regularOpeningHours,googleMapsUri,attributions"
        ),
    )


def choose_place(places):
    print("\nGoogle Maps 검색 결과")

    for index, place in enumerate(places, start=1):
        name = place.get("displayName", {}).get("text", "")
        address = place.get("formattedAddress", "")
        print(f"{index}. {name}")
        print(f"   {address}")

    while True:
        answer = input(
            "이름·주소가 일치하는 번호 입력 / 없으면 Enter: "
        ).strip()

        if not answer:
            return None

        if answer.isdigit() and 1 <= int(answer) <= len(places):
            return places[int(answer) - 1]

        print("목록에 있는 번호를 입력하세요.")


def display_hours(place):
    print("\n출처: Google Maps")
    print("장소:", place.get("displayName", {}).get("text", ""))
    print("주소:", place.get("formattedAddress", ""))

    hours = place.get("regularOpeningHours", {})
    descriptions = hours.get("weekdayDescriptions", [])

    if descriptions:
        print("지도에 등록된 정규 영업시간:")
        for description in descriptions:
            print(" ", description)
    else:
        print("등록 영업시간을 API에서 받지 못했습니다: null")

    print("※ 임시 휴무나 현재 영업 여부를 확인한 결과는 아닙니다.")

    if place.get("googleMapsUri"):
        print("Google Maps:", place["googleMapsUri"])

    for attribution in place.get("attributions", []):
        print(
            "추가 출처:",
            attribution.get("provider", ""),
            attribution.get("providerUri", ""),
        )


def main():
    parser = argparse.ArgumentParser(
        description="최종 후보와 Google 장소 ID 연결 및 영업시간 조회"
    )
    parser.add_argument("input_file", type=Path)

    # 지정하면 이미 연결한 후보만 묻지 않고 상세 조회
    # 연결되지 않은 후보는 검색하지 X
    parser.add_argument(
        "--linked-only",
        action="store_true",
        help="저장된 연결만 사용해 영업시간 조회",
    )

    # 잘못 선택한 지점을 다시 연결할 때 사용
    parser.add_argument(
        "--relink",
        metavar="CANDIDATE_ID",
        help="지점을 다시 선택할 후보 ID",
    )
    args = parser.parse_args()

    if args.linked_only and args.relink:
        parser.error("--linked-only와 --relink는 함께 사용할 수 없습니다.")

    input_file = args.input_file.resolve()
    data = json.loads(input_file.read_text(encoding="utf-8"))

    if not isinstance(data, dict):
        raise ValueError("최종 결과는 JSON 객체여야 합니다.")

    candidates = data.get("candidates")
    if not isinstance(candidates, list):
        raise ValueError("candidates는 목록이어야 합니다.")

    if len(candidates) > 5:
        raise ValueError("이 도구는 최종 후보 최대 5곳만 처리합니다.")

    # API 호출 전에 모든 후보 ID와 이름을 검사
    seen_ids = set()

    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("각 후보는 객체여야 합니다.")

        candidate_id = candidate.get("candidate_id")

        if (
            not isinstance(candidate_id, str)
            or not candidate_id.strip()
            or candidate_id in seen_ids
        ):
            raise ValueError("후보 ID가 없거나 중복됐습니다.")

        seen_ids.add(candidate_id)
        build_query(candidate)

    if args.relink and args.relink not in seen_ids:
        raise ValueError("다시 연결할 후보 ID가 결과에 없습니다.")

    # final_results.json 옆에 별도 연결 파일을 만듭니다.
    links_path = input_file.with_name(
        input_file.stem + ".google_place_links.json"
    )
    links = load_links(links_path, input_file)

    print("지도 연결 파일:", links_path)

    if args.linked_only:
        print("연결된 후보마다 Google 상세 조회 1회를 실행합니다.")

    successful = 0
    failed = 0
    skipped = 0

    for candidate in candidates:
        candidate_id = candidate["candidate_id"]

        if args.relink and candidate_id != args.relink:
            continue

        query = build_query(candidate)

        print("\n" + "=" * 50)
        print("후보:", candidate_id, candidate["name"])
        print("평가:", candidate.get("fit", {}))
        print("수집 상태:", candidate.get("collection_status", "pending"))
        print(
            "네이버지도 검색:",
            "https://map.naver.com/p/search/" + quote(query, safe=""),
        )

        place_id = get_linked_place_id(links, candidate)

        if args.relink:
            # 새 선택이 완료될 때까지 기존 연결은 보존합니다.
            place_id = None

        if args.linked_only and place_id is None:
            print("저장된 지도 연결이 없어 건너뜁니다.")
            skipped += 1
            continue

        if not args.linked_only:
            message = (
                "저장된 지점의 영업시간을 조회할까요?"
                if place_id
                else "Google에서 지점을 검색하고 연결할까요?"
            )
            answer = input(
                message + " [y / Enter로 건너뛰기]: "
            ).strip().lower()

            if answer != "y":
                skipped += 1
                continue

        # API 키 누락은 유료 요청 전에 확인합니다.
        if not os.environ.get("GOOGLE_MAPS_API_KEY"):
            raise ValueError(".env에 GOOGLE_MAPS_API_KEY가 필요합니다.")

        try:
            if place_id is None:
                places = search_places(query)

                if not places:
                    print("검색 결과가 없어 연결하지 않았습니다.")
                    skipped += 1
                    continue

                selected = choose_place(places)

                if selected is None:
                    print("지점을 선택하지 않아 건너뜁니다.")
                    skipped += 1
                    continue

                place_id = selected.get("id")
                if not isinstance(place_id, str) or not place_id.strip():
                    raise RuntimeError("검색 결과에 유효한 장소 ID가 없습니다.")

                links["links"][candidate_id] = {
                    "identity": candidate_identity(candidate),
                    "place_id": place_id,
                }
                save_links(links_path, links)
                print("지도 연결 저장 완료:", candidate_id)

            else:
                print("저장된 장소 ID를 사용합니다. 검색은 생략합니다.")

            # 영업시간은 매번 상세 조회한 값을 표시합니다.
            # 후보 평가와 final_results.json은 수정하지 않습니다.
            place = get_hours(place_id)
            display_hours(place)
            successful += 1

        except (RuntimeError, TimeoutError, ConnectionError):
            failed += 1
            print(
                "지도 조회에 실패했습니다. "
                "기존 후보·평가·지도 연결은 유지합니다."
            )
            print(
                "키·할당량·네트워크를 확인하세요. "
                "지점 연결을 바꾸려면 --relink",
                candidate_id,
                "를 사용하세요.",
            )

    print("\n완료")
    print("상세 조회 성공:", successful)
    print("조회 실패:", failed)
    print("건너뜀:", skipped)
    print("지도 연결 파일:", links_path)
    print("기존 최종 결과와 평가는 유지됩니다.")

# 결과 파일의 후보 정보로 연결 대상을 구분
# Google에서 받은 이름·주소가 아닌, 우리 후보의 기존 정보
def candidate_identity(candidate):
    return {
        "name": candidate["name"],
        "address": candidate.get("address"),
        "query": build_query(candidate),
    }


# 같은 결과 파일의 연결만 재사용
def load_links(path, input_file):
    if not path.exists():
        return {
            "source_file": str(input_file),
            "links": {},
        }

    data = json.loads(path.read_text(encoding="utf-8"))

    if (
        not isinstance(data, dict)
        or data.get("source_file") != str(input_file)
        or not isinstance(data.get("links"), dict)
    ):
        raise ValueError("지도 연결 파일의 구조나 원본 경로가 다릅니다.")

    for candidate_id, entry in data["links"].items():
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("identity"), dict)
            or not isinstance(entry.get("place_id"), str)
            or not entry["place_id"].strip()
        ):
            raise ValueError(f"잘못된 지도 연결: {candidate_id}")

    return data


# 한 장소를 선택할 때마다 연결을 저장
# 임시 파일을 완성한 뒤 교체해 불완전한 저장을 줄임
def save_links(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary.replace(path)


# 후보 ID뿐 아니라 기존 이름·주소가 같은지도 확인
def get_linked_place_id(links, candidate):
    entry = links["links"].get(candidate["candidate_id"])

    if entry is None:
        return None

    if entry["identity"] != candidate_identity(candidate):
        print("후보 정보가 변경되어 기존 지도 연결을 재사용하지 않습니다.")
        return None

    return entry["place_id"]



if __name__ == "__main__":
    main()