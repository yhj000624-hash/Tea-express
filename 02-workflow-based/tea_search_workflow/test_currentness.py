from copy import deepcopy
from datetime import date

from .ranking import attach_evidence_currentness


def main():
    original = {
        "evidence": [{
            "quote": "대화하며 차를 즐길 수 있습니다.",
            "source_url": "https://example.com/place",
            "published_on": "2016-03-17",
        }],
        "assessments": [{
            "criterion": "conversation_company",
            "status": "supported",
            "evidence_strength": "moderate",
            "reason": "동행과 대화하며 차를 즐길 수 있다는 직접 근거가 있습니다.",
            "evidence": "대화하며 차를 즐길 수 있습니다.",
            "source_url": "https://example.com/place",
        }],
    }

    today = date(2026, 9, 19)

    # --------------------------------------------------
    # 1. 오래된 supported 근거
    # --------------------------------------------------

    result = attach_evidence_currentness(
        original,
        as_of=today,
    )

    assessment = result["assessments"][0]

    assert assessment["status"] == "supported"
    assert assessment["evidence_strength"] == "moderate"
    assert assessment["evidence_recency"] == "older_than_window"
    assert assessment["currentness"] == "unverified"

    # deepcopy가 제대로 되었는지 확인
    assert "currentness" not in original["assessments"][0]

    print("PASS: old evidence labeled; original preserved")

    # --------------------------------------------------
    # 2. 작성일 없음
    # --------------------------------------------------

    undated = deepcopy(original)

    undated["evidence"][0]["published_on"] = None

    result = attach_evidence_currentness(
        undated,
        as_of=today,
    )

    assert (
        result["assessments"][0]["evidence_recency"]
        == "date_unknown"
    )

    print("PASS: missing date remains unknown")

    # --------------------------------------------------
    # 3. 최근 근거
    # --------------------------------------------------

    recent = deepcopy(original)

    recent["evidence"][0]["published_on"] = "2026-09-01"

    result = attach_evidence_currentness(
        recent,
        as_of=today,
    )

    assessment = result["assessments"][0]

    assert assessment["evidence_recency"] == "within_window"
    assert assessment["currentness"] == "unverified"

    print(
        "PASS: recent publication does not prove current availability"
    )

    # --------------------------------------------------
    # 4. 같은 인용/URL에 서로 다른 날짜
    # --------------------------------------------------

    conflict = deepcopy(original)

    second = deepcopy(
        conflict["evidence"][0]
    )

    second["published_on"] = "2026-09-01"

    conflict["evidence"].append(second)

    result = attach_evidence_currentness(
        conflict,
        as_of=today,
    )

    assert (
        result["assessments"][0]["evidence_recency"]
        == "date_conflict"
    )

    print("PASS: conflicting dates flagged")

    # --------------------------------------------------
    # 5. unknown / weak
    # 근거는 있으므로 날짜 검사를 해야 함
    # --------------------------------------------------

    weak = deepcopy(original)

    weak["assessments"][0].update({
        "status": "unknown",
        "evidence_strength": "weak",
        "reason": (
            "동행과 대화 관련 단서는 있지만 "
            "실제 대화 환경을 확정하기에는 부족합니다."
        ),
    })

    result = attach_evidence_currentness(
        weak,
        as_of=today,
    )

    assessment = result["assessments"][0]

    assert assessment["status"] == "unknown"
    assert assessment["evidence_strength"] == "weak"

    # 핵심:
    # unknown이어도 weak이면 근거가 있으므로
    # no_evidence가 아니라 날짜를 검사해야 함
    assert (
        assessment["evidence_recency"]
        == "older_than_window"
    )

    assert assessment["source_dates"] == [
        "2016-03-17"
    ]

    print(
        "PASS: unknown / weak evidence still receives recency check"
    )

    # --------------------------------------------------
    # 6. unknown / none
    # 근거 자체가 없으므로 no_evidence
    # --------------------------------------------------

    no_evidence = {
        "evidence": [],
        "assessments": [{
            "criterion": "guided_tasting",
            "status": "unknown",
            "evidence_strength": "none",
            "reason": "관련 근거가 없습니다.",
            "evidence": None,
            "source_url": None,
        }],
    }

    result = attach_evidence_currentness(
        no_evidence,
        as_of=today,
    )

    assessment = result["assessments"][0]

    assert assessment["status"] == "unknown"
    assert assessment["evidence_strength"] == "none"
    assert assessment["evidence_recency"] == "no_evidence"
    assert assessment["source_dates"] == []
    assert assessment["currentness"] == "unverified"

    print(
        "PASS: unknown / none is labeled no_evidence"
    )


if __name__ == "__main__":
    main()