import json
from pathlib import Path
from datetime import datetime, timezone

from .ranking import attach_evidence_currentness


def main():
    source = (
        Path(__file__).resolve().parent
        / "outputs"
        / "20260918T153612_774780Z"
    )

    data = json.loads(
        (source / "final_results.json").read_text(encoding="utf-8")
    )

    for candidate in data["candidates"]:
        updated = attach_evidence_currentness(candidate)

        # 날짜 표시만 추가했으므로 기존 fit은 유지되어야 합니다.
        assert updated["fit"] == candidate["fit"]
        candidate.update(updated)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = source / f"currentness_check_{stamp}.json"

    output.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    for candidate in data["candidates"]:
        print(candidate["name"])

        for assessment in candidate["assessments"]:
            if assessment["status"] != "unknown":
                print(
                    " ",
                    assessment["criterion"],
                    assessment["status"],
                    assessment["evidence_recency"],
                    assessment["currentness"],
                )

    print("저장 완료:", output)


if __name__ == "__main__":
    main()