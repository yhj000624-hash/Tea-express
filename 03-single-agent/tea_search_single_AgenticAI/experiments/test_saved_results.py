
import json
from pathlib import Path

# 기존에 저장한 결과 파일 사용 (API 호출 없음)
RESULT_FILE = Path("results/raw_20261011_071159_531353.json")

CRITERIA = [
    "tea_walk",
    "tea_exhibition_craft",
    "rest",
    "conversation_company",
    "korean_tea_learning",
    "korean_tea_experience",
    "tea_expertise",
    "guided_tasting",
]

SCENARIOS = {
    "산책 중심": ["tea_walk"],
    "한국차 학습과 체험": [
        "korean_tea_learning",
        "korean_tea_experience",
    ],
    "전시와 공예": ["tea_exhibition_craft"],
    "휴식과 대화": ["rest", "conversation_company"],
}

with RESULT_FILE.open("r", encoding="utf-8") as file:
    data = json.load(file)

candidates = data["candidates"]

print("=== 1. 구조 검사 ===")

for place in candidates:
    name = place["name"]
    evaluations = place["evaluations"]
    found = [item["criterion"] for item in evaluations]

    valid = (
        len(found) == 8
        and len(set(found)) == 8
        and set(found) == set(CRITERIA)
    )

    print(name, "PASS" if valid else "FAIL")

print("\n=== 2. 평가 일관성 검사 ===")

for place in candidates:
    issues = []

    for item in place["evaluations"]:
        criterion = item["criterion"]
        status = item["status"]
        strength = item["evidence_strength"]
        quote = item.get("quote")
        url = item.get("source_url")

        if status == "supported":
            if strength not in ("strong", "moderate"):
                issues.append(f"{criterion}: insufficient strength")
            if not quote or not url:
                issues.append(f"{criterion}: missing evidence")

        if status == "unknown" and strength in ("strong", "moderate"):
            issues.append(f"{criterion}: inconsistent unknown")

    if issues:
        print(place["name"], "FAIL", issues)
    else:
        print(place["name"], "PASS")

print("\n=== 3. 목적별 가상 순위 ===")

for scenario, criteria in SCENARIOS.items():
    print(f"\n[{scenario}]")

    scores = []

    for place in candidates:
        evaluations = {
            item["criterion"]: item
            for item in place["evaluations"]
        }

        score = sum(
            1
            for criterion in criteria
            if evaluations.get(criterion, {}).get("status")
            == "supported"
        )

        scores.append((place["name"], score))

    scores.sort(key=lambda x: x[1], reverse=True)

    for name, score in scores:
        print(f"{name}: {score}/{len(criteria)}")



print("\n=== 4. 최종 추천 일관성 검사 ===")

recommendation_file = Path(
    "results/recommendations_20261011_071159_531353.json"
)

with recommendation_file.open("r", encoding="utf-8") as file:
    recommendations_data = json.load(file)

# 모든 검증 그룹의 추천을 모음
groups = [
    "fully_verified",
    "structurally_valid_only",
    "unverified",
    "invalid",
]

recommendations = []

for group in groups:
    for recommendation in recommendations_data.get(group, []):
        recommendations.append((group, recommendation))

# 기존 평가 결과를 장소 이름으로 검색할 수 있도록 정리
candidate_map = {
    place["name"]: place
    for place in candidates
}

for group, recommendation in recommendations:
    name = recommendation["place_name"]
    relevant = recommendation.get("relevant_criteria", [])
    limitations = recommendation.get("limitations", [])
    errors = recommendation.get("format_errors", [])

    issues = []

    if name not in candidate_map:
        issues.append("평가 결과에 없는 장소")

    else:
        evaluations = {
            item["criterion"]: item
            for item in candidate_map[name]["evaluations"]
        }

        for criterion in relevant:
            if criterion not in CRITERIA:
                issues.append(f"존재하지 않는 criterion: {criterion}")
                continue

            status = evaluations[criterion]["status"]

            if status != "supported":
                issues.append(
                    f"{criterion}: 추천 근거로 사용했지만 "
                    f"실제 status는 {status}"
                )

    if not relevant:
        issues.append("추천 근거 criterion 없음")

    if recommendation.get("candidate_verification_status") != group:
        issues.append("추천 그룹과 검증 상태 불일치")

    if errors:
        issues.append(f"format_errors 존재: {errors}")

    print(f"\n{name}")

    if issues:
        print("FAIL")
        for issue in issues:
            print(" -", issue)
    else:
        print("PASS")

    print("추천 근거:", ", ".join(relevant))
    print("한계점 개수:", len(limitations))
