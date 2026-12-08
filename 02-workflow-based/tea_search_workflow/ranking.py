from copy import deepcopy
from datetime import date, datetime, timezone

VALID_ASSESSMENT_STATUSES = {
    "supported",
    "contradicted",
    "unknown",
}

VALID_EVIDENCE_STRENGTHS = {
    "strong",
    "moderate",
    "weak",
    "none",
}

# 모든 후보에게 동일하게 적용할 평가 항목(장소 평가 기준)
FIT_CRITERIA = {
    "S2": {
        "tea_walk": (
            "이 찻집을 핵심 방문지로 두고, 차를 마신 전후에 "
            "주변 산책까지 자연스럽게 연결할 수 있는가?"
        ),
        "tea_exhibition_craft": (
            "이 찻집을 중심으로 차 경험과 전시·공예·문화 공간을 "
            "하나의 짧은 외출로 연결할 수 있는가?"
        ),
    },
    "S3": {
        "rest": (
            "이 장소에서 차를 마시며 일정 시간 편안하게 "
            "머물고 쉴 수 있는가?"
        ),
        "conversation_company": (
            "친구·연인·가족 등 동행자와 함께 앉아 "
            "차를 마시며 대화하기에 적합한가?"
        ),
    },
    "S4": {
        "korean_tea_learning": (
            "방문자가 한국차에 대해 새로운 지식이나 "
            "문화적 맥락을 배울 수 있는가?"
        ),
        "korean_tea_experience": (
            "방문자가 한국 차문화를 행동이나 프로그램 형태로 "
            "직접 체험할 수 있는가?"
        ),
    },
    "S5": {
        "tea_expertise": (
            "차의 종류·산지·품종·제다·우림 등에 대해 "
            "전문적인 정보나 안내를 받을 수 있는가?"
        ),
        "guided_tasting": (
            "여러 차를 비교하거나 설명을 들으면서 "
            "맛·향·특징의 차이를 탐색할 수 있는가?"
        ),
    },
}


EVALUATION_RUBRICS = {
    "tea_walk": {
        "question": (
            "이 찻집을 핵심 방문지로 두고, 차를 마신 전후에 "
            "주변 산책까지 자연스럽게 연결할 수 있는가?"
        ),
        "required_conditions": [
            "차 중심 공간이어야 한다.",
            "주변에 실제로 걸어서 연결 가능한 거리·장소·동선이 있어야 한다.",
        ],
        "strong": (
            "차 중심 공간임이 명확하고, 실제 도보 거리·동선·주변 목적지가 "
            "구체적으로 확인되며 찻집 방문과 산책을 하나의 짧은 외출로 "
            "연결할 수 있다."
        ),
        "moderate": (
            "차 중심 공간이며 도보권에 산책 목적지가 명확히 존재하지만, "
            "실제 동선이나 찻집과의 연결성이 구체적으로 확인되지는 않는다."
        ),
        "weak": (
            "차 중심 공간은 확인되지만 인사동, 한옥 골목, 분위기 좋은 동네처럼 "
            "산책 가능성을 추정할 지역적 단서만 존재한다."
        ),
        "unknown": (
            "주변 환경이나 도보 연결성을 판단할 관련 정보가 없다."
        ),
        "contradicted": (
            "주변 보행 환경이 매우 좋지 않거나, 주변 장소와 연결하려면 "
            "차량 이동이 필요하다는 명확한 근거가 있다."
        ),
    },

    "tea_exhibition_craft": {
        "question": (
            "이 찻집을 중심으로 차 경험과 전시·공예·문화 공간을 "
            "하나의 짧은 외출로 자연스럽게 연결할 수 있는가?"
        ),
        "required_conditions": [
            "차 중심 공간이어야 한다.",
            "주변에 실제로 연결 가능한 전시·공예·문화 관련 장소가 있어야 한다.",
        ],
        "strong": (
            "찻집과 전시·공예·문화 경험이 동일 공간 또는 매우 가까운 거리에서 "
            "실제로 연결 가능하다."
        ),
        "moderate": (
            "도보권에 관련 문화 공간이 명확히 존재하지만 "
            "찻집과 직접적인 연계는 확인되지 않는다."
        ),
        "weak": (
            "예술적인 동네, 공예 분위기, 인사동 위치 등 "
            "문화 경험 가능성을 추정할 지역적 단서만 있다."
        ),
        "unknown": (
            "주변 전시·공예·문화공간에 관한 정보가 없다."
        ),
        "contradicted": (
            "관련 문화시설과의 접근성이 낮거나 실제로 연결하기 어렵다는 "
            "명확한 근거가 있다."
        ),
    },

    "rest": {
        "question": (
            "이 장소에서 차를 마시며 일정 시간 편안하게 머물고 쉴 수 있는가?"
        ),
        "required_conditions": [
            "실제로 앉아 머물 수 있는 공간이 있어야 한다.",
            "편안함·조용함·여유로운 체류를 뒷받침하는 근거가 있어야 한다.",
        ],
        "strong": (
            "좌석 구조, 공간 크기, 조용함, 혼잡도 등이 구체적으로 확인되고 "
            "여유롭게 머물기 좋다는 직접적인 근거가 있다."
        ),
        "moderate": (
            "조용함·편안함·넓은 공간 등에 대한 구체적 근거가 있지만 "
            "체류 환경 전체를 직접 확인하기에는 일부 추론이 필요하다."
        ),
        "weak": (
            "아늑하다, 분위기가 좋다, 한옥이라 편안하다 등 "
            "휴식을 암시하는 추상적 표현만 있다."
        ),
        "unknown": (
            "좌석, 공간 크기, 소음, 혼잡도 등을 판단할 정보가 없다."
        ),
        "contradicted": (
            "매우 협소함, 장시간 이용 제한, 높은 회전율, 과도한 혼잡, "
            "테이크아웃 중심 등 휴식에 반대되는 사실이 확인된다."
        ),
    },

    "conversation_company": {
        "question": (
            "친구·연인·가족 등 동행자와 함께 앉아 "
            "차를 마시며 대화하기에 적합한가?"
        ),
        "required_conditions": [
            "2인 이상이 함께 앉을 수 있어야 한다.",
            "대화하기에 무리가 없는 공간·좌석·환경이어야 한다.",
        ],
        "strong": (
            "2~4인 좌석이나 테이블 구성이 명확하고, 좌석 간격·공간 구조·"
            "동행 방문 적합성에 대한 직접적인 근거가 있다."
        ),
        "moderate": (
            "동행 방문 사례가 반복적으로 확인되고 2인 이상 좌석도 확인되지만 "
            "대화 적합성까지 직접 설명되지는 않는다."
        ),
        "weak": (
            "데이트하기 좋다, 친구와 오기 좋다 같은 "
            "단편적 추천 또는 평가 표현만 있다."
        ),
        "unknown": (
            "좌석 형태나 동행 적합성을 판단할 정보가 없다."
        ),
        "contradicted": (
            "1인 좌석 중심, 매우 협소함, 대화 제한, 짧은 체류 중심 등 "
            "동행 대화에 반대되는 사실이 확인된다."
        ),
    },

    "korean_tea_learning": {
        "question": (
            "방문자가 한국차에 대해 새로운 지식이나 문화적 맥락을 배울 수 있는가?"
        ),
        "required_conditions": [
            "한국차와 관련된 설명이 있어야 한다.",
            "단순 판매가 아니라 차에 대한 이해를 돕는 정보 제공이 있어야 한다.",
        ],
        "strong": (
            "한국차의 종류·산지·제다·우림법·역사·문화 등에 대한 설명이 "
            "직접 제공되며 직원·티마스터 등의 안내가 명확히 확인된다."
        ),
        "moderate": (
            "메뉴·자료에 한국차 설명이 상세하거나 "
            "직원이 설명해준다는 구체적 근거가 반복적으로 있다."
        ),
        "weak": (
            "한국차 판매, 전통찻집, 한옥, 전통적인 분위기 등 "
            "관련성은 있지만 학습 경험을 직접 증명하지 못한다."
        ),
        "unknown": (
            "한국차에 대한 설명 또는 안내 여부를 확인할 수 없다."
        ),
        "contradicted": (
            "한국차는 판매하지만 별도 설명이나 정보 제공이 없다고 "
            "명확히 확인된다."
        ),
    },

    "korean_tea_experience": {
        "question": (
            "방문자가 한국 차문화를 단순히 보는 것을 넘어 "
            "행동이나 프로그램 형태로 직접 체험할 수 있는가?"
        ),
        "required_conditions": [
            "단순 차 주문 이상의 경험이어야 한다.",
            "방문자가 직접 참여하는 요소가 있어야 한다.",
        ],
        "strong": (
            "다도·다례 체험, 차 우리는 과정 참여, 차문화 클래스, 예약형 체험, "
            "전통 차 의식 참여 등이 명확히 확인된다."
        ),
        "moderate": (
            "방문자가 직접 차를 우리거나 체험 일부에 참여할 수 있으며 "
            "설명과 참여가 결합된 형태가 확인된다."
        ),
        "weak": (
            "전통찻집, 한국차 메뉴, 한옥, 전통 분위기 등 "
            "문화적 관련성만 있고 실제 체험 여부는 불명확하다."
        ),
        "unknown": (
            "체험 프로그램이나 참여 방식에 대한 정보가 없다."
        ),
        "contradicted": (
            "일반 주문 방식만 운영하고 별도의 체험 요소가 없다고 "
            "명확히 확인된다."
        ),
    },

    "tea_expertise": {
        "question": (
            "차의 종류·산지·품종·제다·우림 등에 대해 "
            "전문적인 정보나 안내를 받을 수 있는가?"
        ),
        "required_conditions": [
            "차에 대한 전문적인 정보가 있어야 한다.",
            "단순히 차 종류가 많은 것 이상으로 설명·안내가 제공되어야 한다.",
        ],
        "strong": (
            "티마스터·전문가 설명, 산지·품종·제다 방식 설명, "
            "우림 온도·시간 안내, 전문 큐레이션 등이 직접 확인된다."
        ),
        "moderate": (
            "메뉴에 산지·품종·특징이 상세하거나 "
            "직원의 전문적인 설명에 대한 반복적인 근거가 있다."
        ),
        "weak": (
            "차 종류가 많다, 프리미엄 티, 고급차, 차 전문점 등의 "
            "표현만 존재한다."
        ),
        "unknown": (
            "차 전문성이나 설명 수준을 판단할 정보가 없다."
        ),
        "contradicted": (
            "별도 설명 없이 완제품 음료 형태로만 판매하거나 "
            "전문 안내가 없다고 명확히 확인된다."
        ),
    },

    "guided_tasting": {
        "question": (
            "여러 차를 비교하거나 설명을 들으면서 "
            "맛·향·특징의 차이를 탐색할 수 있는가?"
        ),
        "required_conditions": [
            "둘 이상의 차를 비교할 수 있는 방식이 있거나",
            "시음 과정에 설명·안내가 포함되어야 한다.",
        ],
        "strong": (
            "공식 티 테이스팅 프로그램, 비교 시음 세트, 티마스터 안내형 tasting, "
            "여러 차를 순서대로 맛보는 코스 등이 명확히 존재한다."
        ),
        "moderate": (
            "직원 안내를 받으며 여러 차를 선택·비교할 수 있거나 "
            "여러 종류를 소량 시음할 수 있다는 구체적 근거가 있다."
        ),
        "weak": (
            "차 종류가 많음, 직원 추천, 메뉴 설명이 자세함 등 "
            "시음 가능성을 암시하지만 실제 비교 시음은 확인되지 않는다."
        ),
        "unknown": (
            "비교 시음이나 안내형 시음 여부에 대한 정보가 없다."
        ),
        "contradicted": (
            "단일 음료 주문 방식만 제공하거나 "
            "비교 시음·테이스팅 서비스가 없다고 명확히 확인된다."
        ),
    },
}

#1. 평가 집계 함수(평가 상태)
def summarize_fit(statuses: list[str]) -> dict:
    """각 판단 상태의 개수를 계산합니다."""
    return {
        "supported": statuses.count("supported"),
        "contradicted": statuses.count("contradicted"),
        "unknown": statuses.count("unknown"), # 장소가 나쁘거나 해당 경험을 제공하지 않는다는 뜻이 아님
    }

# 적합성 평가를 유지하면서 인용 근거의 날짜 정보를 별도로 기록
def attach_evidence_currentness(
    candidate: dict,
    max_age_days: int = 365,
    as_of: date | None = None,
) -> dict:
    """근거의 작성 시점과 현재 확인 여부를 구분해 기록합니다."""
    if type(max_age_days) is not int or max_age_days < 0:
        raise ValueError("max_age_days는 0 이상의 정수여야 합니다.")

    today = as_of or datetime.now(timezone.utc).date()
    result = deepcopy(candidate)

    for assessment in result["assessments"]:
        # 현재 운영·제공 여부를 검증하는 별도 기능은 아직 없습니다.
        assessment["currentness"] = "unverified"
        assessment["recency_checked_on"] = today.isoformat()
        assessment["source_dates"] = []
        
        # 근거 자체가 없는 경우만 no_evidence
        if (
            assessment["status"] == "unknown"
            and assessment.get("evidence_strength") == "none"
        ):
            assessment["evidence_recency"] = "no_evidence"
            continue

        # 해당 평가에서 실제 인용한 문구·URL과 연결되는 근거만 확인
        matched = [
            source
            for source in result["evidence"]
            if source.get("source_url") == assessment["source_url"]
            and isinstance(source.get("quote"), str)
            and assessment["evidence"] in source["quote"]
        ]

        if not matched:
            raise ValueError("평가의 인용 근거를 찾을 수 없습니다.")

        dates = set()

        for source in matched:
            value = source.get("published_on")
            if value is None:
                continue

            if not isinstance(value, str):
                raise ValueError("published_on은 날짜 문자열이어야 합니다.")

            published = date.fromisoformat(value)

            if published.isoformat() != value or published > today:
                raise ValueError("올바르지 않은 작성일입니다.")

            dates.add(published)

        assessment["source_dates"] = [
            value.isoformat() for value in sorted(dates)
        ]

        if not dates:
            recency = "date_unknown"
        elif len(dates) > 1:
            # 같은 인용·URL에 서로 다른 작성일이 붙으면 선택하지 않고 표시
            recency = "date_conflict"
        else:
            age_days = (today - next(iter(dates))).days
            recency = (
                "within_window"
                if age_days <= max_age_days
                else "older_than_window"
            )

        assessment["evidence_recency"] = recency

    return result


def assign_candidate_ids(candidates: list[dict]) -> list[dict]:
    """이번 실행 안에서 후보를 구분할 ID를 부여합니다."""
    result = deepcopy(candidates)

    for index, candidate in enumerate(result, start=1):
        candidate["candidate_id"] = f"place_{index:03d}"

    return result


# 평가 누락·중복·잘못된 ID·출처 없는 인용을 막음
def merge_initial_assessments(
    candidates: list[dict],
    assessment_data: dict,
) -> list[dict]:
    """
    후보별 평가 결과를 candidate_id 기준으로 연결하고,
    8개 평가 항목의 누락·중복·상태·근거·근거 강도를 검사한 뒤
    Python에서 fit을 집계합니다.
    """

    if not isinstance(assessment_data, dict):
        raise ValueError("평가 결과는 객체여야 합니다.")

    items = assessment_data.get("candidates")

    if not isinstance(items, list):
        raise ValueError(
            "평가 결과의 candidates는 목록이어야 합니다."
        )

    # 원본 candidates는 변경하지 않음
    result = deepcopy(candidates)

    by_id = {
        candidate["candidate_id"]: candidate
        for candidate in result
    }

    if len(by_id) != len(result):
        raise ValueError("후보 ID가 중복됐습니다.")

    # 반드시 존재해야 하는 8개 평가 항목
    expected = {
        (segment, criterion)
        for segment, criteria in FIT_CRITERIA.items()
        for criterion in criteria
    }

    seen_ids = set()

    # ==================================================
    # 후보별 평가 검사
    # ==================================================

    for item in items:
        if not isinstance(item, dict):
            raise ValueError(
                "각 후보 평가 결과는 객체여야 합니다."
            )

        candidate_id = item.get("candidate_id")

        if (
            not isinstance(candidate_id, str)
            or candidate_id not in by_id
        ):
            raise ValueError(
                f"알 수 없는 후보 ID: {candidate_id}"
            )

        if candidate_id in seen_ids:
            raise ValueError(
                f"후보 평가가 중복됐습니다: {candidate_id}"
            )

        seen_ids.add(candidate_id)

        candidate = by_id[candidate_id]

        assessments = item.get("assessments")

        if not isinstance(assessments, list):
            raise ValueError(
                "assessments는 목록이어야 합니다."
            )

        seen_criteria = set()

        # ==============================================
        # 후보 한 곳의 8개 assessment 검사
        # ==============================================

        for assessment in assessments:
            if not isinstance(assessment, dict):
                raise ValueError(
                    "각 평가 항목은 객체여야 합니다."
                )

            # ------------------------------------------
            # 1. segment / criterion 검사
            # ------------------------------------------

            segment = assessment.get("segment")
            criterion = assessment.get("criterion")

            if (
                not isinstance(segment, str)
                or not isinstance(criterion, str)
            ):
                raise ValueError(
                    "segment와 criterion은 문자열이어야 합니다."
                )

            key = (
                segment,
                criterion,
            )

            if key not in expected:
                raise ValueError(
                    f"잘못된 평가 항목: {key}"
                )

            if key in seen_criteria:
                raise ValueError(
                    f"중복된 평가 항목: {key}"
                )

            seen_criteria.add(key)

            # ------------------------------------------
            # 2. status 검사
            # ------------------------------------------

            status = assessment.get("status")

            if (
                not isinstance(status, str)
                or status not in VALID_ASSESSMENT_STATUSES
            ):
                raise ValueError(
                    f"허용되지 않은 평가 상태: {status}"
                )

            # ------------------------------------------
            # 3. evidence_strength 검사
            # ------------------------------------------

            evidence_strength = assessment.get(
                "evidence_strength"
            )

            if (
                not isinstance(evidence_strength, str)
                or evidence_strength
                not in VALID_EVIDENCE_STRENGTHS
            ):
                raise ValueError(
                    "허용되지 않은 evidence_strength: "
                    f"{evidence_strength}"
                )

            # ------------------------------------------
            # 4. reason 검사
            # ------------------------------------------

            reason = assessment.get("reason")

            if (
                not isinstance(reason, str)
                or not reason.strip()
            ):
                raise ValueError(
                    "각 평가에는 reason이 필요합니다."
                )

            # ------------------------------------------
            # 5. evidence / source_url 필드 존재 검사
            # ------------------------------------------

            if (
                "evidence" not in assessment
                or "source_url" not in assessment
            ):
                raise ValueError(
                    "evidence와 source_url 항목이 필요합니다."
                )

            quote = assessment["evidence"]
            url = assessment["source_url"]

            # ------------------------------------------
            # 6. status + evidence_strength 조합 검사
            # ------------------------------------------

            if status == "supported":

                if evidence_strength not in {
                    "strong",
                    "moderate",
                }:
                    raise ValueError(
                        "supported의 evidence_strength는 "
                        "strong 또는 moderate여야 합니다."
                    )

                if (
                    not isinstance(quote, str)
                    or not quote.strip()
                    or not isinstance(url, str)
                    or not url.strip()
                ):
                    raise ValueError(
                        "supported에는 근거와 URL이 필요합니다."
                    )

            elif status == "unknown":

                # 관련 단서는 있지만 충분하지 않음
                if evidence_strength == "weak":

                    if (
                        not isinstance(quote, str)
                        or not quote.strip()
                        or not isinstance(url, str)
                        or not url.strip()
                    ):
                        raise ValueError(
                            "unknown / weak에는 "
                            "관련 근거와 URL이 필요합니다."
                        )

                # 관련 근거 자체가 없음
                elif evidence_strength == "none":

                    if (
                        quote is not None
                        or url is not None
                    ):
                        raise ValueError(
                            "unknown / none의 evidence와 "
                            "source_url은 null이어야 합니다."
                        )

                else:
                    raise ValueError(
                        "unknown의 evidence_strength는 "
                        "weak 또는 none이어야 합니다."
                    )

            elif status == "contradicted":

                if evidence_strength not in {
                    "strong",
                    "moderate",
                }:
                    raise ValueError(
                        "contradicted의 evidence_strength는 "
                        "strong 또는 moderate여야 합니다."
                    )

                if (
                    not isinstance(quote, str)
                    or not quote.strip()
                    or not isinstance(url, str)
                    or not url.strip()
                ):
                    raise ValueError(
                        "contradicted에는 "
                        "반대 근거와 URL이 필요합니다."
                    )

            # ------------------------------------------
            # 7. 실제 후보 evidence에 존재하는 근거인지 검사
            # ------------------------------------------
            #
            # unknown / none만 근거가 없으므로 검사하지 않음.
            # supported, contradicted, unknown / weak은
            # 실제 candidate evidence와 연결되어야 함.

            if evidence_strength != "none":

                matched = any(
                    source.get("source_url") == url
                    and isinstance(
                        source.get("quote"),
                        str,
                    )
                    and quote in source["quote"]
                    for source in candidate["evidence"]
                )

                if not matched:
                    raise ValueError(
                        f"{candidate_id}: 후보 근거에서 "
                        "인용문을 찾을 수 없습니다."
                    )

        # ==============================================
        # 여기부터는 for assessment 바깥
        # ==============================================

        # 8개 평가 항목이 모두 존재하는지 검사
        if seen_criteria != expected:
            missing = expected - seen_criteria
            extra = seen_criteria - expected

            if missing:
                raise ValueError(
                    f"{candidate_id}: 평가 항목 누락: "
                    f"{sorted(missing)}"
                )

            if extra:
                raise ValueError(
                    f"{candidate_id}: 잘못된 평가 항목: "
                    f"{sorted(extra)}"
                )

        # 검증된 assessment를 후보에 저장
        candidate["assessments"] = deepcopy(
            assessments
        )

        # ranking 방식은 아직 기존 status 기반 유지
        candidate["fit"] = summarize_fit(
            [
                assessment["status"]
                for assessment in assessments
            ]
        )

    # ==================================================
    # 여기부터는 for item 바깥
    # ==================================================

    # 후보 자체가 평가에서 누락됐는지 검사
    if seen_ids != set(by_id):
        missing_candidate_ids = (
            set(by_id) - seen_ids
        )

        raise ValueError(
            "평가가 누락된 후보: "
            f"{sorted(missing_candidate_ids)}"
        )

    return result

# 중복 후보를 합치는 기능(예:s2와 s3검색에 각각 나와도 후보를 하나로 만들기)
def deduplicate_candidates(candidates: list[dict]) -> list[dict]:
    """이름과 주소가 일치하는 후보를 하나로 합치고
     discovered_by와 evidence를 보존합니다."""
    merged = []
    index_by_key = {}

    for candidate in candidates:
        name = "".join(candidate["name"].split())
        address = "".join((candidate["address"] or "").split())

        # 이름 또는 주소가 없으면 자동으로 합치지 않음
        if not name or not address:
            merged.append(deepcopy(candidate))
            continue

        key = (name, address)

        if key not in index_by_key:   # 이미 발견한 장소가 결과 목록의 몇 번째에 있는지 기억
            index_by_key[key] = len(merged)
            merged.append(deepcopy(candidate))
            continue

        existing = merged[index_by_key[key]]

        for field in ("discovered_by", "evidence"):
            for item in candidate[field]:
                if item not in existing[field]:
                    existing[field].append(deepcopy(item))

    return merged


# 충족 항목이 많은 후보를 우선하고, 동점이면 반대 근거가 적은 후보를 우선
def rank_review_candidates(candidates: list[dict]) -> list[dict]:
    """같은 수의 평가 항목을 가진 후보들을 fit 기준으로 정렬합니다."""
    return sorted(
        candidates,
        key=lambda candidate: (
            -candidate["fit"]["supported"],
            candidate["fit"]["contradicted"],
        ),
    )

# 5. 초기 평가 결과를 보고 우선순위를 정해서 앞에서 5곳을 고르는 함수
def select_top_candidates(
    candidates: list[dict],
    max_candidates: int = 5,
) -> dict:
    """
    초기 평가 결과를 기준으로
    추가 조사할 후보를 최대 max_candidates개 선택합니다.
    """

    # 후보 수 제한은 0 이상의 정수만 허용합니다.
    if type(max_candidates) is not int or max_candidates < 0:
        raise ValueError("max_candidates는 0 이상의 정수여야 합니다.")

    ranked = rank_review_candidates(candidates)

    selected = ranked[:max_candidates]
    unselected = ranked[max_candidates:]

    return {
        "max_candidates": max_candidates,
        "candidates": selected,
        "unselected_candidates": unselected,
        "selection_method": "initial_fit_ranking",
    }




#최종 검토 상태를 기록하는 단계: 사람이 근거를 보고 직접 결정
def apply_review_decisions(
    data: dict,
    decisions: dict,
    reviewer: str,
) -> dict:
    """후보 ID로 사람의 수집 결정을 연결하고 검토 이력을 보존합니다."""
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("검토자 이름이 필요합니다.")

    if not isinstance(decisions, dict):
        raise ValueError("decisions는 객체여야 합니다.")

    result = deepcopy(data)
    candidates = result.get("candidates")

    if not isinstance(candidates, list):
        raise ValueError("candidates는 목록이어야 합니다.")

    by_id = {}

    for candidate in candidates:
        candidate_id = candidate.get("candidate_id")

        if not isinstance(candidate_id, str) or not candidate_id:
            raise ValueError("후보 ID가 필요합니다.")

        if candidate_id in by_id:
            raise ValueError(f"중복 후보 ID: {candidate_id}")

        by_id[candidate_id] = candidate

    valid_statuses = {"pending", "included", "rejected"}
    reviewed_at = datetime.now(timezone.utc).isoformat()

    for candidate_id, decision in decisions.items():
        if candidate_id not in by_id:
            raise ValueError(f"검토 대상에 없는 ID: {candidate_id}")

        if not isinstance(decision, dict):
            raise ValueError("각 검토 결정은 객체여야 합니다.")

        status = decision.get("status")
        reason = decision.get("reason")

        if not isinstance(status, str) or status not in valid_statuses:
            raise ValueError(f"허용되지 않은 수집 상태: {status}")

        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"{candidate_id}: 검토 사유가 필요합니다.")

        candidate = by_id[candidate_id]

        candidate.setdefault("review_history", []).append({
            "previous_status": candidate.get("collection_status"),
            "status": status,
            "reason": reason.strip(),
            "reviewer": reviewer.strip(),
            "reviewed_at": reviewed_at,
        })

        candidate["collection_status"] = status

    return result

