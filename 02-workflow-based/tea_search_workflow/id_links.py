#평가 근거·추가 조사 URL을 ID로 연결
#평가 Agent: evidence_id 선택 → Python이 인용문·URL 연결
# 조사 계획 Agent: source_id 선택 → Python이 URL 연결
# 품질 검증 Agent의 quote/location_quote 검사는 기존대로 유지
# 이 변경은 평가·재평가의 인용 복사와 추가 조사 URL 복사를 제거

from copy import deepcopy



def prepare_assessment_input(data: dict) -> dict:
    """검증된 evidence만 평가 Agent에 전달하고 고유 ID를 붙입니다."""
    result = {"candidates": []}
    seen = set()

    for candidate in data["candidates"]:
        candidate_id = candidate["candidate_id"]

        if candidate_id in seen:
            raise ValueError(f"후보 ID 중복: {candidate_id}")
        seen.add(candidate_id)

        evidence = []
        for index, source in enumerate(candidate["evidence"], start=1):
            item = deepcopy(source)
            item["evidence_id"] = f"{candidate_id}:e{index:03d}"
            evidence.append(item)

        result["candidates"].append({
            "candidate_id": candidate_id,
            "name": candidate["name"],
            "evidence": evidence,
            "quality_flags": deepcopy(candidate.get("quality_flags", [])),
        })

    return result

def resolve_assessments(prepared: dict, output: dict) -> dict:
    """
    선택한 evidence_id를 실제 evidence/source_url로 변환합니다.

    - supported / strong|moderate:
        evidence_id 필요
    - contradicted / strong|moderate:
        evidence_id 필요
    - unknown / weak:
        evidence_id 필요
    - unknown / none:
        evidence_id는 null
    """

    if not isinstance(output, dict):
        raise ValueError("평가 출력은 객체여야 합니다.")

    items = output.get("candidates")

    if not isinstance(items, list):
        raise ValueError("평가 candidates는 목록이어야 합니다.")

    by_id = {
        candidate["candidate_id"]: candidate
        for candidate in prepared["candidates"]
    }

    # output을 복사하기 때문에
    # evidence_strength와 reason도 그대로 보존됩니다.
    result = deepcopy(output)

    seen = set()

    for candidate in result["candidates"]:

        if not isinstance(candidate, dict):
            raise ValueError("각 후보 평가는 객체여야 합니다.")

        candidate_id = candidate.get("candidate_id")

        if (
            not isinstance(candidate_id, str)
            or candidate_id not in by_id
        ):
            raise ValueError(
                f"알 수 없는 후보 ID: {candidate_id}"
            )

        if candidate_id in seen:
            raise ValueError(
                f"중복 후보 평가: {candidate_id}"
            )

        seen.add(candidate_id)

        # 이 후보가 실제로 가지고 있는 evidence_id 목록
        evidence_by_id = {
            item["evidence_id"]: item
            for item in by_id[candidate_id]["evidence"]
        }

        def validate_evidence_scope(assessment: dict, source: dict) -> None:
            evidence_scope = source.get("evidence_scope", "all")
            criterion = assessment.get("criterion")

            if evidence_scope == "s2_context":
                if criterion not in {
                    "tea_walk",
                    "tea_exhibition_craft",
                }:
                    raise ValueError(
                        f"{candidate_id}: "
                        f"s2_context 근거는 "
                        f"tea_walk 또는 tea_exhibition_craft에만 사용할 수 있습니다. "
                        f"현재 criterion: {criterion}"
                    )

        assessments = candidate.get("assessments")

        if not isinstance(assessments, list):
            raise ValueError(
                "assessments는 목록이어야 합니다."
            )

        for assessment in assessments:

            if not isinstance(assessment, dict):
                raise ValueError(
                    "각 평가는 객체여야 합니다."
                )


            # 1. 필요한 출력 필드 확인

            if "evidence_id" not in assessment:
                raise ValueError(
                    "evidence_id가 필요합니다."
                )

            status = assessment.get("status")
            evidence_strength = assessment.get(
                "evidence_strength"
            )
            reason = assessment.get("reason")
            evidence_id = assessment["evidence_id"]

            # 2. evidence_strength 확인

            if evidence_strength not in {
                "strong",
                "moderate",
                "weak",
                "none",
            }:
                raise ValueError(
                    f"잘못된 evidence_strength: "
                    f"{evidence_strength}"
                )

            # 3. reason 확인

            if (
                not isinstance(reason, str)
                or not reason.strip()
            ):
                raise ValueError(
                    "각 평가에는 reason이 필요합니다."
                )

            # 4. supported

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
                    not isinstance(evidence_id, str)
                    or evidence_id not in evidence_by_id
                ):
                    raise ValueError(
                        f"{candidate_id}: "
                        f"허용되지 않은 근거 ID: "
                        f"{evidence_id}"
                    )

                source = evidence_by_id[evidence_id]

                validate_evidence_scope(
                    assessment,
                    source,
                )

                assessment["evidence"] = source["quote"]
                assessment["source_url"] = (
                    source["source_url"]
                )

            # 5. contradicted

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
                    not isinstance(evidence_id, str)
                    or evidence_id not in evidence_by_id
                ):
                    raise ValueError(
                        f"{candidate_id}: "
                        f"허용되지 않은 근거 ID: "
                        f"{evidence_id}"
                    )

                source = evidence_by_id[evidence_id]
                validate_evidence_scope(
                    assessment,
                    source,
                )

                assessment["evidence"] = source["quote"]
                assessment["source_url"] = (
                    source["source_url"]
                )

            # 6. unknown

            elif status == "unknown":

                # 관련 단서는 존재하지만
                # criterion을 support하기에는 약한 경우
                if evidence_strength == "weak":

                    if (
                        not isinstance(evidence_id, str)
                        or evidence_id not in evidence_by_id
                    ):
                        raise ValueError(
                            f"{candidate_id}: "
                            "unknown / weak에는 "
                            "유효한 evidence_id가 필요합니다."
                        )

                    source = evidence_by_id[evidence_id]
                    validate_evidence_scope(
                        assessment,
                        source,
                    )

                    assessment["evidence"] = (
                        source["quote"]
                    )
                    assessment["source_url"] = (
                        source["source_url"]
                    )

                # 관련 근거 자체가 없는 경우
                elif evidence_strength == "none":

                    if evidence_id is not None:
                        raise ValueError(
                            "unknown / none의 "
                            "evidence_id는 null이어야 합니다."
                        )

                    assessment["evidence"] = None
                    assessment["source_url"] = None

                else:
                    raise ValueError(
                        "unknown의 evidence_strength는 "
                        "weak 또는 none이어야 합니다."
                    )

            else:
                raise ValueError(
                    f"잘못된 평가 상태: {status}"
                )

    if seen != set(by_id):
        raise ValueError(
            "평가가 누락된 후보가 있습니다."
        )

    # 8개 항목의 누락·중복 검사는
    # merge_initial_assessments가 담당
    return result


def prepare_plan_input(data: dict) -> dict:
    """후보별 허용 출처에 ID를 붙이고 중복 URL을 제거합니다."""
    result = deepcopy(data)

    for target in result["targets"]:
        sources = []
        seen_urls = set()

        for evidence in target["evidence"]:
            url = evidence["source_url"]
            if url in seen_urls:
                continue
            seen_urls.add(url)

            sources.append({
                "source_id": (
                    f"{target['place_id']}:s{len(sources) + 1:03d}"
                ),
                "source_url": url,
                "quote": evidence.get("quote"),
            })

        target["sources"] = sources
        del target["evidence"]

    return result


def resolve_plan(prepared: dict, output: dict) -> dict:
    """후보자 본인의 source_id로부터 URL을 취득"""
    if not isinstance(output, dict):
        raise ValueError("계획 출력은 객체(Object)이어야 합니다.")

    plans = output.get("plans")
    if not isinstance(plans, list):
        raise ValueError("plans는 목록이어야 합니다.")

    targets = {
        target["place_id"]: target
        for target in prepared["targets"]
    }
    result = deepcopy(output)
    seen = set()

    for plan in result["plans"]:
        if not isinstance(plan, dict):
            raise ValueError("각 계획은 객체여야 합니다.")

        place_id = plan.get("place_id")
        if not isinstance(place_id, str) or place_id not in targets:
            raise ValueError(f"알 수 없는 조사 대상: {place_id}")
        if place_id in seen:
            raise ValueError(f"중복 조사 계획: {place_id}")
        seen.add(place_id)

        sources = {
            source["source_id"]: source["source_url"]
            for source in targets[place_id]["sources"]
        }

        actions = plan.get("actions")
        if not isinstance(actions, list):
            raise ValueError("actions는 목록이어야 합니다.")

        for action in actions:
            if not isinstance(action, dict):
                raise ValueError("각 action은 객체여야 합니다.")
            if "source_id" not in action:
                raise ValueError("source_id가 필요합니다.")

            if action.get("action") == "read_page":
                source_id = action["source_id"]
                if not isinstance(source_id, str) or source_id not in sources:
                    raise ValueError(
                        f"{place_id}: 허용되지 않은 출처 ID: {source_id}"
                    )
                if action.get("query") is not None:
                    raise ValueError("read_page의 query는 null이어야 합니다.")

                action["url"] = sources[source_id]

            elif action.get("action") == "search":
                if action["source_id"] is not None:
                    raise ValueError("search의 source_id는 null이어야 합니다.")
                action["url"] = None

            else:
                raise ValueError("action은 search 또는 read_page여야 합니다.")

    if seen != set(targets):
        raise ValueError("계획이 누락된 후보가 있습니다.")

    # 횟수·검색어·중복 요청·target_criteria는 기존 실행 단계가 검사
    return result
