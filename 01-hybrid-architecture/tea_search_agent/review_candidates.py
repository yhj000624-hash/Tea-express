import json
from pathlib import Path

from .ranking import apply_review_decisions, save_candidates


def main():
    base_dir = Path(__file__).resolve().parent

    input_files = sorted(
        base_dir.glob("collected_candidates_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not input_files:
        raise FileNotFoundError("collected_candidates 파일이 없습니다.")

    input_path = input_files[0]

    with input_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    decisions = {
        "아름다운차박물관": "supported",
        "인사동찻집": "supported",
        "토오베": "pending",
        "반짝반짝 빛나는": "supported",
        "청운다원": "pending",
    }

    reviewed_data = apply_review_decisions(data, decisions)

    output_path = save_candidates(
        reviewed_data,
        "reviewed_candidates.json",
    )

    print("검토 결과 저장:", output_path)


if __name__ == "__main__":
    main()