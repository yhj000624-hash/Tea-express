import json
from pathlib import Path

from .ranking import apply_review_decisions


def main():
    # 반드시 검토하려는 실행 폴더를 지정합니다.
    folder = (
        Path(__file__).resolve().parent
        / "outputs"
        / "20260918T122944_554480Z"
    )

    input_path = folder / "final_results.json"
    data = json.loads(input_path.read_text(encoding="utf-8"))

    # 사람이 검토한 후보만 추가합니다.
    # 아래는 '포함 승인'이 아니라 '보류' 예시입니다.
    decisions = {
        "place_001": {
            "status": "pending",
            "reason": "주요 근거가 2013년 기사여서 현재 운영 여부 확인 필요",
        },
    }

    reviewed = apply_review_decisions(
        data,
        decisions,
        reviewer="yhj00",
    )

    output_path = folder / "reviewed_results.json"

    # 기존 검토 파일이 있으면 덮어쓰지 않습니다.
    with output_path.open("x", encoding="utf-8") as file:
        json.dump(reviewed, file, ensure_ascii=False, indent=2)

    print("검토 결과 저장:", output_path)


if __name__ == "__main__":
    main()