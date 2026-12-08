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


def validate_criteria(evaluations):
    errors = []

    if not isinstance(evaluations, list):
        return ["criteria must be a list"]

    for index, criterion in enumerate(evaluations):
        if not isinstance(criterion, str):
            errors.append(
                f"Criterion {index}: must be a string"
            )

    if errors:
        return errors

    for criterion in CRITERIA:
        count = evaluations.count(criterion)

        if count == 0:
            errors.append(f"Missing criterion: {criterion}")

        elif count > 1:
            errors.append(f"Duplicate criterion: {criterion}")

    for criterion in evaluations:
        if criterion not in CRITERIA:
            errors.append(f"Unknown criterion: {criterion}")

    return errors


def validate_evaluation_values(evaluations):
    errors = []

    valid_statuses = {"supported", "unknown", "contradicted"}
    valid_strengths = {"strong", "moderate", "weak", "none"}

    if not isinstance(evaluations, list):
        return ["evaluations must be a list"]

    for index, item in enumerate(evaluations):
        if not isinstance(item, dict):
            errors.append(f"Evaluation {index}: must be an object")
            continue

        criterion = item.get("criterion")
        status = item.get("status")
        strength = item.get("evidence_strength")

        if not isinstance(criterion, str) or not criterion.strip():
            errors.append(f"Evaluation {index}: missing criterion")
            criterion = f"Evaluation {index}"

        if status not in valid_statuses:
            errors.append(f"{criterion}: Invalid status: {status}")
            continue

        if strength not in valid_strengths:
            errors.append(f"{criterion}: Invalid strength: {strength}")
            continue

        if status in {"supported", "contradicted"}:
            if strength not in {"strong", "moderate"}:
                errors.append(
                    f"{criterion}: {status} requires strong or moderate evidence"
                )

        if status == "unknown" and strength not in {"weak", "none"}:
            errors.append(
                f"{criterion}: unknown requires weak or none evidence"
            )

    return errors



def validate_evidence(evaluations):
    """평가 근거의 기본 구조를 검증합니다."""

    errors = []

    if not isinstance(evaluations, list):
        return ["evaluations must be a list"]

    for index, item in enumerate(evaluations):

        if not isinstance(item, dict):
            errors.append(
                f"Evaluation {index}: must be an object"
            )
            continue

        criterion = item.get("criterion")
        status = item.get("status")
        strength = item.get("evidence_strength")
        quote = item.get("quote")
        source_url = item.get("source_url")

        label = (
            criterion
            if isinstance(criterion, str) and criterion.strip()
            else f"Evaluation {index}"
        )

        # quote와 source_url의 자료형 확인
        for field, value in (
            ("quote", quote),
            ("source_url", source_url),
        ):
            if value is not None and not isinstance(value, str):
                errors.append(
                    f"{label}: {field} must be a string or null"
                )

        has_quote = isinstance(quote, str) and bool(quote.strip())
        has_url = (
            isinstance(source_url, str)
            and bool(source_url.strip())
        )

        # quote와 URL은 함께 있어야 함
        if has_quote != has_url:
            errors.append(
                f"{label}: quote and source_url must "
                "both be present or null"
            )

        # supported / contradicted는 근거 필수
        if status in {"supported", "contradicted"}:
            if not (has_quote and has_url):
                errors.append(
                    f"{label}: {status} requires "
                    "quote and source_url"
                )

        # unknown / weak은 관련 단서가 있어야 함
        if status == "unknown" and strength == "weak":
            if not (has_quote and has_url):
                errors.append(
                    f"{label}: unknown/weak requires "
                    "quote and source_url"
                )

        # unknown / none은 근거가 없어야 함
        if status == "unknown" and strength == "none":
            if quote is not None or source_url is not None:
                errors.append(
                    f"{label}: unknown/none requires "
                    "null quote and source_url"
                )

    return errors

def validate_candidate_identity(candidate):
    """후보 장소의 이름과 주소를 검증합니다."""

    if not isinstance(candidate, dict):
        return ["candidate must be an object"]

    errors = []

    name = candidate.get("name")
    address = candidate.get("address")

    if not isinstance(name, str) or not name.strip():
        errors.append("Candidate name is missing")

    if not isinstance(address, str) or not address.strip():
        errors.append("Candidate address is missing")

    return errors

def validate_english_support(candidate):
    """영어 지원 평가의 구조와 근거 존재 여부를 검증합니다."""

    if not isinstance(candidate, dict):
        return ["candidate must be an object"]

    errors = []
    name = candidate.get("name", "Unknown candidate")
    support = candidate.get("english_support")

    if not isinstance(support, dict):
        return [f"{name}: english_support must be an object"]

    activities = {
        "tea_learning",
        "tea_experience",
        "tea_expertise",
        "guided_tasting",
    }

    valid_statuses = {"supported", "contradicted", "unknown"}

    for activity in activities:
        status = support.get(activity)

        if status not in valid_statuses:
            errors.append(
                f"{name}: invalid English support status "
                f"for {activity}: {status}"
            )

    evidence = support.get("evidence")

    if not isinstance(evidence, list):
        return errors + [
            f"{name}: english_support.evidence must be a list"
        ]

    activities_with_evidence = set()

    for index, item in enumerate(evidence):
        if not isinstance(item, dict):
            errors.append(
                f"{name}: English evidence {index} must be an object"
            )
            continue

        activity = item.get("activity")
        quote = item.get("quote")
        source_url = item.get("source_url")

        if not isinstance(activity, str) or activity not in activities:
            errors.append(
                f"{name}: invalid English evidence activity: {activity}"
            )
            continue

        has_quote = isinstance(quote, str) and bool(quote.strip())
        has_url = isinstance(source_url, str) and bool(source_url.strip())

        if not has_quote:
            errors.append(f"{name}: {activity} missing quote")

        if not has_url:
            errors.append(f"{name}: {activity} missing source_url")

        if has_quote and has_url:
            activities_with_evidence.add(activity)

    for activity in activities:
        status = support.get(activity)

        if status in {"supported", "contradicted"}:
            if activity not in activities_with_evidence:
                errors.append(
                    f"{name}: {activity} requires English support evidence"
                )

    return errors

def validate_source_verification(candidate):
    """핵심 근거와 영어 지원 근거의 원문 검증 상태를 확인한다."""

    errors = []
    name = candidate.get("name", "Unknown candidate")

    def check(item, label):
        quote = item.get("quote")
        url = item.get("source_url")
        status = item.get("source_verification_status")

        if not isinstance(quote, str) or not quote.strip():
            errors.append(f"{name}: {label} missing quote")
            return

        if not isinstance(url, str) or not url.strip():
            errors.append(f"{name}: {label} missing source_url")
            return

        if status != "verified":
            errors.append(
                f"{name}: {label} source not independently "
                f"verified ({status})"
            )

    # 1. 핵심 criterion 근거
    evaluations = candidate.get("evaluations", [])

    if not isinstance(evaluations, list):
        return [f"{name}: evaluations must be a list"]

    for evaluation in evaluations:
        if not isinstance(evaluation, dict):
            errors.append(f"{name}: invalid evaluation item")
            continue

        if evaluation.get("status") in {"supported", "contradicted"}:
            check(
                evaluation,
                evaluation.get("criterion", "unknown")
            )

    # 2. 영어 지원 근거
    support = candidate.get("english_support", {})

    if not isinstance(support, dict):
        errors.append(f"{name}: english_support must be an object")
        return errors

    evidence = support.get("evidence", [])

    if not isinstance(evidence, list):
        errors.append(
            f"{name}: english_support.evidence must be a list"
        )
        return errors

    for item in evidence:
        if not isinstance(item, dict):
            errors.append(f"{name}: invalid English evidence item")
            continue

        check(
            item,
            f"english_support.{item.get('activity', 'unknown')}"
        )

    return errors