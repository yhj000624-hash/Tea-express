import json
from google import genai
from dotenv import load_dotenv
from pathlib import Path


load_dotenv(dotenv_path=Path(__file__).with_name(".env"))


def load_search_result(file_path):
    """Search Agent가 저장한 JSON 결과를 읽는다."""

    with open(file_path, "r", encoding="utf-8") as file:
        result = json.load(file)

    return result


def prepare_review_items(result):
    """각 찻집의 평가를 Reviewer가 확인할 항목으로 정리한다."""

    review_items = []

    for candidate in result["candidates"]:
        name = candidate["name"]

        for evaluation in candidate["evaluations"]:
            review_items.append({
                "place_name": name,
                "criterion": evaluation["criterion"],
                "status": evaluation["status"],
                "evidence_strength": evaluation["evidence_strength"],
                "reason": evaluation["reason"],
                "quote": evaluation.get("quote"),
                "source_url": evaluation.get("source_url"),
            })

    return review_items


def review_evaluations(review_items):
    """Gemini를 이용해 평가와 근거의 일치 여부를 검토한다."""

    if not isinstance(review_items, list) or not review_items:
        raise ValueError("review_items must be a nonempty list")

    normalized_items = []

    required_fields = (
        "place_name",
        "criterion",
        "status",
        "evidence_strength",
        "reason",
    )

    for index, item in enumerate(review_items):
        if not isinstance(item, dict):
            raise ValueError(
                f"review_items[{index}] must be an object"
            )

        for field in required_fields:
            if field not in item:
                raise ValueError(
                    f"review_items[{index}] missing {field}"
                )

        normalized_item = item.copy()

        # 근거가 없는 경우 quote/source_url 생략 허용
        normalized_item.setdefault("quote", None)
        normalized_item.setdefault("source_url", None)

        # supported 평가에는 실제 인용문과 출처가 필요함
        if normalized_item["status"] == "supported":
            if not normalized_item["quote"]:
                raise ValueError(
                    f"review_items[{index}] supported but missing quote"
                )

            if not normalized_item["source_url"]:
                raise ValueError(
                    f"review_items[{index}] supported but missing source_url"
                )

        normalized_items.append(normalized_item)
    client = genai.Client()

    principle_path = Path(__file__).with_name("Principle.txt")

    principles = principle_path.read_text(
        encoding="utf-8"
    )

    prompt = f"""
    당신은 Tea-Express의 독립적인 Evidence Reviewer입니다.

    Search Agent의 평가를 무조건 승인하지 마세요.
    Principle.txt에 정의된 평가 기준과 근거를 비교하여
    의미적으로 올바른 평가인지 검토하세요.

    [Tea-Express 공통 원칙]
    {principles}

    [검토할 평가]
    {json.dumps(normalized_items, ensure_ascii=False, indent=2)}

    각 평가에 대해 다음 5가지를 확인하세요.

    1. PLACE MATCH
    - quote가 실제로 해당 place_name에 관한 내용인지 판단하세요.
    - 다른 장소에 관한 근거라면 fail입니다.
    - 장소 일치 여부를 판단할 수 없으면 uncertain입니다.

    2. CRITERION MATCH
    - quote가 criterion의 required_conditions를 충족하는지 판단하세요.
    - 단순히 관련 단어가 등장한다는 이유로 승인하지 마세요.
    - Principle의 strong, moderate, weak, unknown,
      contradicted 규칙을 적용하세요.
    - weak 근거만으로 supported를 승인하지 마세요.

    3. STATUS CONSISTENCY
    - status와 evidence_strength가 실제 근거에 부합하는지 확인하세요.
    - 근거가 부족한데 supported로 평가했다면 fail입니다.
    - 근거 부족을 정직하게 unknown으로 기록한 경우에는
      그 판단이 적절하다면 pass를 부여하세요.

    4. CURRENT AVAILABILITY
    - 교육, 체험, 시음 프로그램의 현재 운영 여부를
      주장한다면 이를 뒷받침하는 근거가 필요합니다.
    - 과거 프로그램 소개만으로 현재 운영을 확정하지 마세요.
    - 현재 운영 여부가 확인되지 않았더라도
      Agent가 이를 명확히 불확실하다고 표시했다면
      그 자체를 오류로 취급하지 마세요.

    5. REASON CONSISTENCY
    - reason이 quote에서 실제로 도출되는 결론인지 확인하세요.
    - 인용문에 없는 내용을 확대 해석했다면 fail입니다.

    [중요한 제한]
    - 제공된 quote와 source_url만으로 검토하세요.
    - 직접 웹페이지를 방문한 것처럼 주장하지 마세요.
    - URL이 존재한다는 사실만으로
      출처의 진위나 최신성이 확인되는 것은 아닙니다.
    - 판단에 필요한 정보가 부족하면 uncertain으로 기록하세요.
    - 단, 근거 부족을 올바르게 unknown으로 평가한 경우에는
      pass가 가능합니다.

    [판정 기준]
    pass:
    평가와 근거가 Principle에 부합함.

    fail:
    평가와 근거 사이에 명확한 모순이나 과장된 해석이 있음.

    uncertain:
    제공된 정보만으로 평가의 적절성을 판단할 수 없음.

    모든 평가를 빠짐없이 검토하고
    각 항목의 이유를 한국어로 작성하세요.

    반드시 다음 JSON 형식으로만 응답하세요.

    {{
      "reviews": [
        {{
          "place_name": "장소명",
          "criterion": "평가 기준",
          "review_status": "pass",
          "review_reason": "검토 이유"
        }}
      ]
    }}
    """

    response = client.models.generate_content(
        model="gemini-3.6-flash",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": {
                "type": "OBJECT",
                "properties": {
                    "reviews": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "place_name": {"type": "STRING"},
                                "criterion": {"type": "STRING"},
                                "review_status": {
                                    "type": "STRING",
                                    "enum": ["pass", "fail", "uncertain"],
                                },
                                "review_reason": {"type": "STRING"},
                            },
                            "required": [
                                "place_name",
                                "criterion",
                                "review_status",
                                "review_reason",
                            ],
                        },
                    },
                },
                "required": ["reviews"],
            },
        },
    )

    if not response.text:
        raise ValueError("Reviewer 응답이 비어 있습니다.")

    return json.loads(response.text)


def validate_review_result(review_items, review_result):
    """Reviewer 입력과 출력의 구조 및 대응 관계를 검증합니다."""

    errors = []

    if not isinstance(review_items, list) or not review_items:
        return ["review_items must be a nonempty list"]

    expected = []

    for index, item in enumerate(review_items):
        if not isinstance(item, dict):
            errors.append(f"review_items[{index}] must be an object")
            continue

        name = item.get("place_name")
        criterion = item.get("criterion")

        if not isinstance(name, str) or not name.strip():
            errors.append(f"review_items[{index}] missing place_name")

        if not isinstance(criterion, str) or not criterion.strip():
            errors.append(f"review_items[{index}] missing criterion")

        if (
            isinstance(name, str) and name.strip()
            and isinstance(criterion, str) and criterion.strip()
        ):
            expected.append((name, criterion))

    if len(expected) != len(set(expected)):
        errors.append("Duplicate review input identities")

    if not isinstance(review_result, dict):
        return errors + ["Reviewer response must be an object"]

    reviews = review_result.get("reviews")

    if not isinstance(reviews, list):
        return errors + ["Reviewer reviews must be a list"]

    actual = []
    allowed_statuses = {"pass", "fail", "uncertain"}

    for index, review in enumerate(reviews):
        if not isinstance(review, dict):
            errors.append(f"reviews[{index}] must be an object")
            continue

        name = review.get("place_name")
        criterion = review.get("criterion")
        status = review.get("review_status")
        reason = review.get("review_reason")

        if not isinstance(name, str) or not name.strip():
            errors.append(f"reviews[{index}] missing place_name")

        if not isinstance(criterion, str) or not criterion.strip():
            errors.append(f"reviews[{index}] missing criterion")

        if status not in allowed_statuses:
            errors.append(
                f"reviews[{index}] invalid review_status: {status}"
            )

        if not isinstance(reason, str) or not reason.strip():
            errors.append(f"reviews[{index}] missing review_reason")

        if (
            isinstance(name, str) and name.strip()
            and isinstance(criterion, str) and criterion.strip()
        ):
            actual.append((name, criterion))

    if len(reviews) != len(review_items):
        errors.append(
            f"Review count mismatch: expected {len(review_items)}, "
            f"received {len(reviews)}"
        )

    if len(actual) != len(set(actual)):
        errors.append("Duplicate Reviewer result identities")

    for key in set(expected) - set(actual):
        errors.append(f"Missing Reviewer result: {key}")

    for key in set(actual) - set(expected):
        errors.append(f"Unexpected Reviewer result: {key}")

    for review in reviews:
        if not isinstance(review, dict):
            continue

        if review.get("review_status") in {"fail", "uncertain"}:
            errors.append(
                f"Reviewer rejected or could not verify "
                f"{review.get('place_name')} / "
                f"{review.get('criterion')}: "
                f"{review.get('review_reason')}"
            )


def main():
    """저장된 Search Agent 결과를 검토하고 저장한다."""

    results_dir = Path(__file__).with_name("results")

    # 가장 최근에 저장된 원본 JSON 찾기
    raw_files = sorted(results_dir.glob("raw_*.json"))

    if not raw_files:
        print("[ERROR] 저장된 Search Agent 결과가 없습니다.")
        return

    latest_file = raw_files[-1]
    print(f"[INPUT] {latest_file.name}")

    # Search Agent 결과 불러오기
    result = load_search_result(latest_file)

    # Reviewer 검토 항목 준비
    review_items = prepare_review_items(result)

    print(f"[REVIEW ITEMS] {len(review_items)}")

    # Gemini Reviewer 실행
    review_result = review_evaluations(review_items)
    
    errors = validate_review_result(review_items, review_result)

    if errors:
        print("\n[REVIEW VALIDATION ERROR]")
        for error in errors:
            print("-", error)
        return

    print("[REVIEW VALIDATION OK]")

    # 검토 결과 저장
    output_path = results_dir / (
        latest_file.stem.replace("raw_", "review_") + ".json"
    )

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            review_result,
            file,
            ensure_ascii=False,
            indent=2
        )

    print(f"[REVIEW SAVED] {output_path.name}")



if __name__ == "__main__":
    main()
