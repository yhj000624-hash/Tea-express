
def validate_search_result(result):
    """Search Agent의 Output Contract를 검증합니다."""

    errors = []

    if not isinstance(result, dict):
        return ["Search result must be an object"]

    candidates = result.get("candidates")

    if not isinstance(candidates, list):
        return ["candidates must be a list"]

    allowed_source_types = {"search_summary", "page_content"}
    seen_candidates = set()

    for index, candidate in enumerate(candidates):
        label = f"Candidate {index}"

        if not isinstance(candidate, dict):
            errors.append(f"{label}: must be an object")
            continue

        name = candidate.get("name")
        address = candidate.get("address")

        if not isinstance(name, str) or not name.strip():
            errors.append(f"{label}: missing name")

        if not isinstance(address, str) or not address.strip():
            errors.append(f"{label}: missing address")

        if (
            isinstance(name, str) and name.strip()
            and isinstance(address, str) and address.strip()
        ):
            identity = (name.strip().casefold(), address.strip().casefold())

            if identity in seen_candidates:
                errors.append(f"{label}: duplicate candidate")

            seen_candidates.add(identity)

        evidence = candidate.get("evidence")

        if not isinstance(evidence, list):
            errors.append(f"{label}: evidence must be a list")
        else:
            for evidence_index, item in enumerate(evidence):
                evidence_label = f"{label} evidence {evidence_index}"

                if not isinstance(item, dict):
                    errors.append(f"{evidence_label}: must be an object")
                    continue

                quote = item.get("quote")
                source_url = item.get("source_url")
                source_type = item.get("source_type")

                if not isinstance(quote, str) or not quote.strip():
                    errors.append(f"{evidence_label}: missing quote")

                if not isinstance(source_url, str) or not source_url.strip():
                    errors.append(f"{evidence_label}: missing source_url")

                if source_type not in allowed_source_types:
                    errors.append(
                        f"{evidence_label}: invalid source_type"
                    )

        unresolved = candidate.get("unresolved_questions")

        if not isinstance(unresolved, list):
            errors.append(
                f"{label}: unresolved_questions must be a list"
            )
        elif any(
            not isinstance(question, str) or not question.strip()
            for question in unresolved
        ):
            errors.append(
                f"{label}: unresolved_questions must contain "
                "nonempty strings"
            )

    return errors
