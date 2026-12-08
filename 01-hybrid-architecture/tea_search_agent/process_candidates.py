import json
from pathlib import Path

from .ranking import (
    save_candidates, 
    deduplicate_candidates,
    select_review_candidates,
)

# 같은 폴더의 입력 JSON을 읽고, 이미 작성한 save_candidates 함수에 전달
def main():
    input_path = Path(__file__).with_name("agent_candidates_input.json")

    with input_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    # 중복 제거 전 데이터를 저장하고 → 중복을 합치고 → 결과를 따로 저장
    save_candidates(data, "recovered_candidates_before_merge.json")

    before_count = len(data["candidates"])
    data["candidates"] = deduplicate_candidates(data["candidates"])

    saved_path = save_candidates(data, "recovered_candidates.json")

    print(f"중복 제거: {before_count}곳 → {len(data['candidates'])}곳")
    print("저장 완료:", saved_path)


    review_data = select_review_candidates(
        data["candidates"],
        max_candidates=5,
    )

    review_path = save_candidates(
        review_data,
        "review_candidates.json",
    )

    print("검토 대상 수:", len(review_data["candidates"]))
    print("미선정 후보 수:", len(review_data["unselected_candidates"]))

    for candidate in review_data["candidates"]:
        print("검토 대상:", candidate["name"])

    print("검토 대상 저장:", review_path)

if __name__ == "__main__":
    main()