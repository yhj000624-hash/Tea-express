import asyncio
import copy
import json
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

APP_NAME = "tea_express_agentic"
USER_ID = "test_user"
SESSION_ID = "insadong_test"
MAX_RETRIES = 2

CRITERIA = (
    "tea_walk", "tea_exhibition_craft", "rest", "conversation_company",
    "korean_tea_learning", "korean_tea_experience", "tea_expertise", "guided_tasting",
)
COMPARE_FIELDS = ("status", "evidence_strength", "reason", "quote", "source_url")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def review_key(item):
    if not isinstance(item, dict):
        return None
    name, criterion = item.get("place_name"), item.get("criterion")
    return (name, criterion) if text(name) and text(criterion) else None


class ReviewTracker:
    """Bind each tool response to its own input snapshot, never to a global last input."""
    def __init__(self):
        self.tool_call_counts = {"search_places": 0, "read_page": 0, "review_evidence": 0}
        self.pending = []
        self.records = {}
        self.errors = []
        self.history = []
        self.owners = {}

    @property
    def reviewer_call_count(self):
        return self.tool_call_counts["review_evidence"]

    def call(self, call):
        name = getattr(call, "name", None)
        if isinstance(name, str):
            self.tool_call_counts[name] = self.tool_call_counts.get(name, 0) + 1
        if name != "review_evidence":
            return
        args = getattr(call, "args", None)
        items = args.get("review_items") if isinstance(args, dict) else None
        batch = {"id": getattr(call, "id", None), "inputs": {}, "errors": []}
        if not isinstance(items, list) or not items:
            batch["errors"].append("review_items must be a nonempty array")
        else:
            for item in items:
                key = review_key(item)
                if key is None:
                    batch["errors"].append("Invalid review input identity")
                elif key in batch["inputs"]:
                    batch["errors"].append(f"Duplicate review input: {key}")
                else:
                    normalized_item = copy.deepcopy(item)
                    normalized_item.setdefault("quote", None)
                    normalized_item.setdefault("source_url", None)

                    batch["inputs"][key] = normalized_item

                    self.records[key] = (
                        copy.deepcopy(normalized_item),
                        None,
                        "Reviewer response pending",
                    )

                    self.owners[key] = batch

        self.pending.append(batch)
        self.history.append({"kind": "call", "id": batch["id"], "args": copy.deepcopy(args)})
        self.errors.extend(batch["errors"])

    def response(self, response):
        if getattr(response, "name", None) != "review_evidence":
            return
        data = getattr(response, "response", None)
        response_id = getattr(response, "id", None)
        matches = [b for b in self.pending if b["id"] == response_id] if response_id else self.pending
        self.history.append({"kind": "response", "id": response_id, "data": copy.deepcopy(data)})
        if len(matches) != 1:
            self.errors.append(
                "Unmatched or ambiguous Reviewer response"
            )
            return
        batch = matches[0]
        self.pending.remove(batch)
        error = None
        if batch["errors"]:
            error = "; ".join(batch["errors"])
        if not isinstance(data, dict) or data.get("status") != "success":
            error = "Reviewer tool failed or returned an invalid response"
        reviews = data.get("reviews") if isinstance(data, dict) else None
        if not isinstance(reviews, list):
            error = "Reviewer reviews must be an array"
            reviews = []
        index = {}
        for review in reviews:
            key = review_key(review)
            if key is None or key not in batch["inputs"] or key in index:
                error = "Malformed, unexpected or duplicate Reviewer item"
            else:
                index[key] = copy.deepcopy(review)

        missing = set(batch["inputs"]) - set(index)

        if missing:
            error = (
                (error + "; ") if error else ""
            ) + f"Missing Reviewer results: {sorted(missing)}"

        if error:
            self.errors.append(error)

        for key, item in batch["inputs"].items():
            # If a newer batch covers the same key, its completion owns the result.
            if self.owners.get(key) is not batch:
                continue
            self.records[key] = (item, index.get(key), error)


    def active_errors(self):
        """현재 해결되지 않은 Reviewer 오류를 반환한다."""
        errors = []

        # 호출과 연결되지 않은 응답 오류
        errors.extend(
            error for error in self.errors
            if error == "Unmatched or ambiguous Reviewer response"
        )

        # 응답 대기 중인 호출
        for batch in self.pending:
            errors.append(
                f"Reviewer response pending: {batch['id']}"
            )

        # 최신 검토가 실패했거나 결과가 누락된 평가
        for key, (item, review, error) in self.records.items():
            if error:
                errors.append(f"{key}: {error}")
            elif not isinstance(review, dict):
                errors.append(f"{key}: Reviewer result missing")

        return errors

    def assess(self, name, evaluation):
        criterion = evaluation.get("criterion")
        record = self.records.get((name, criterion)) if text(name) and text(criterion) else None
        if record is None:
            return "not_reviewed", "Reviewer was not called for this evaluation"
        reviewed, review, error = record
        if error or not isinstance(review, dict):
            return "not_reviewed", error or "Reviewer result missing"
        if any(field not in reviewed or field not in evaluation or
               reviewed[field] != evaluation[field] for field in COMPARE_FIELDS):
            return "not_reviewed", "Final evaluation differs from Reviewer input"

        status, reason = review.get("review_status"), review.get("review_reason")

        if status not in ("pass", "fail", "uncertain") or not text(reason):
            return "not_reviewed", "Invalid Reviewer status or reason"

        return status, reason


def guarded_validation(function, value, label):
    try:
        errors = function(value)
        if not isinstance(errors, list) or any(not isinstance(e, str) for e in errors):
            return [f"{label}: validator returned an invalid error list"]
        return errors
    except Exception as exc:
        return [f"{label}: validator failed ({type(exc).__name__}: {exc})"]


def verify(item, verifier):
    """Overwrite agent-supplied verification flags using the real local verifier."""
    try:
        url, quote = item.get("source_url"), item.get("quote")
        if any(v is not None and not isinstance(v, str) for v in (url, quote)):
            raise ValueError("quote/source_url must be text or null")
        outcome = verifier(source_url=url, quote=quote)
        if not isinstance(outcome, dict):
            raise ValueError("source verifier must return an object")
        # Preserve evidence and Reviewer inputs even if a verifier returns extra fields.
        for key, value in outcome.items():
            if key not in (*COMPARE_FIELDS, "criterion", "review_status", "review_reason"):
                item[key] = value
        return []
    except Exception as exc:
        return [f"Source verification failed: {type(exc).__name__}: {exc}"]


def process_result(raw, tracker, validators, verifier):
    """Pure orchestration; injected validators/verifier permit offline tests."""
    result = copy.deepcopy(raw)
    report = []
    global_errors = []
    candidates = result.get("candidates") if isinstance(result, dict) else None
    if not isinstance(result, dict):
        result = {"original_payload": result}
    if not isinstance(candidates, list):
        global_errors.append("candidates must be an array")
        candidates = []
    if not candidates:
        global_errors.append("No candidates returned")
    names = Counter(c.get("name") for c in candidates if isinstance(c, dict) and text(c.get("name")))
    valid, verified = [], []
    for i, candidate in enumerate(candidates):
        structure_errors, source_errors, reviewer_errors = [], [], []
        if not isinstance(candidate, dict):
            report.append({"index": i, "structure_passed": False, "source_passed": False,
                           "reviewer_passed": False, "fully_verified": False,
                           "structure_errors": ["candidate must be an object"],
                           "source_errors": ["candidate cannot be checked"],
                           "reviewer_errors": ["candidate cannot be reviewed"]})
            continue
        name = candidate.get("name")
        if not text(name) or names.get(name, 0) != 1:
            structure_errors.append("Missing or duplicate candidate name")
            reviewer_errors.append("Candidate identity is missing or ambiguous")
        evaluations = candidate.get("evaluations")
        if not isinstance(evaluations, list) or not evaluations:
            structure_errors.append("evaluations must be a nonempty array")
            source_errors.append("No evaluation evidence to verify")
            reviewer_errors.append("No evaluations to review")
            evaluations = []
        criteria = []
        for evaluation in evaluations:
            if not isinstance(evaluation, dict):
                structure_errors.append("evaluation must be an object")
                source_errors.append("Invalid evaluation evidence")
                reviewer_errors.append("Invalid evaluation")
                continue
            criterion = evaluation.get("criterion")
            criteria.append(criterion)
            if not text(criterion) or criterion not in CRITERIA:
                structure_errors.append("Invalid criterion")
            # Content rules remain in the existing validation.py, not duplicated here.
            if not text(evaluation.get("reason")):
                structure_errors.append(f"{criterion}: missing reason")
            for field in ("quote", "source_url"):
                if evaluation.get(field) is not None and not isinstance(evaluation[field], str):
                    structure_errors.append(f"{criterion}: invalid {field} type")
            review_status, reason = tracker.assess(name, evaluation)
            evaluation["review_status"], evaluation["review_reason"] = review_status, reason
            if review_status != "pass":
                reviewer_errors.append(f"{criterion}: {review_status}: {reason}")
            source_errors.extend(verify(evaluation, verifier))
        for criterion in CRITERIA:
            if criteria.count(criterion) != 1:
                structure_errors.append(f"{criterion}: must occur exactly once")
                reviewer_errors.append(f"{criterion}: missing or duplicate evaluation")
        english = candidate.get("english_support", {})
        if not isinstance(english, dict):
            structure_errors.append("english_support must be an object")
            source_errors.append("Invalid English support evidence")
        else:
            evidence = english.get("evidence", [])
            if not isinstance(evidence, list):
                structure_errors.append("english_support.evidence must be an array")
                source_errors.append("Invalid English support evidence array")
            else:
                for item in evidence:
                    if isinstance(item, dict):
                        source_errors.extend(verify(item, verifier))
                    else:
                        structure_errors.append("English evidence must be an object")
                        source_errors.append("Invalid English evidence")
        for label, value in (
            ("validate_criteria", criteria), ("validate_evaluation_values", evaluations),
            ("validate_evidence", evaluations), ("validate_candidate_identity", candidate),
            ("validate_english_support", candidate),
        ):
            structure_errors.extend(guarded_validation(validators[label], value, label))
        source_errors.extend(guarded_validation(validators["validate_source_verification"], candidate,
                                               "validate_source_verification"))
        validation = {
            "structure_passed": not structure_errors, "source_passed": not source_errors,
            "reviewer_passed": not reviewer_errors,
            "fully_verified": not (structure_errors or source_errors or reviewer_errors),
            "structure_errors": structure_errors, "source_errors": source_errors,
            "reviewer_errors": reviewer_errors,
        }
        candidate["validation"] = validation
        report.append({"index": i, "name": name, **validation, "passed": validation["fully_verified"],
                       "errors": structure_errors + source_errors + reviewer_errors})
        if validation["structure_passed"]:
            valid.append(candidate)
        if validation["fully_verified"]:
            verified.append(candidate)
    groups = {"fully_verified": [], "structurally_valid_only": [], "unverified": [], "invalid": []}
    recommendations = result.get("recommendations")
    recommendation_errors = []


    # Validate the Agent's recommendation summary.
    summary = result.get("recommendation_summary")

    if not isinstance(summary, dict):
        recommendation_errors.append(
            "recommendation_summary must be an object"
        )
    else:
        status = summary.get("status")
        reason = summary.get("reason")
        unmet = summary.get("unmet_requirements")

        if status not in ("recommended", "no_match"):
            recommendation_errors.append(
                "Invalid recommendation_summary.status"
            )

        if not text(reason):
            recommendation_errors.append(
                "Missing recommendation_summary.reason"
            )

        if not isinstance(unmet, list) or any(
            not text(item) for item in unmet
        ):
            recommendation_errors.append(
                "unmet_requirements must be an array of strings"
            )

        if isinstance(recommendations, list):
            if not recommendations and status != "no_match":
                recommendation_errors.append(
                    "Empty recommendations require no_match status"
                )

            if recommendations and status != "recommended":
                recommendation_errors.append(
                    "Nonempty recommendations require recommended status"
                )

            if not recommendations and (
                not isinstance(unmet, list) or not unmet
            ):
                recommendation_errors.append(
                    "No-match result requires unmet requirements"
                )

    if not isinstance(recommendations, list):
        recommendation_errors.append("recommendations must be an array")
        recommendations = []

    rec_names = Counter(r.get("place_name") for r in recommendations
                        if isinstance(r, dict) and text(r.get("place_name")))

    rec_ranks = Counter(
        r.get("rank")
        for r in recommendations
        if isinstance(r, dict)
        and type(r.get("rank")) is int
        and r.get("rank") >= 1
    )

    by_name = {c["name"]: c for c in candidates if isinstance(c, dict) and text(c.get("name"))
               and names[c["name"]] == 1}
    for recommendation in recommendations:
        errors = []
        if not isinstance(recommendation, dict):
            groups["invalid"].append({"original": recommendation, "errors": ["recommendation must be an object"]})
            recommendation_errors.append("recommendation must be an object")
            continue
        entry = copy.deepcopy(recommendation)
        name, rank = entry.get("place_name"), entry.get("rank")
        candidate = by_name.get(name) if text(name) else None
        if candidate is None or rec_names.get(name, 0) != 1:
            errors.append("Missing, unknown or duplicate recommendation name")

        if type(rank) is not int or rank < 1:
            errors.append("Invalid rank")
        elif rec_ranks[rank] > 1:
            errors.append(f"Duplicate recommendation rank: {rank}")

        relevant = entry.get("relevant_criteria")
        if not isinstance(relevant, list) or any(not text(c) or c not in CRITERIA for c in relevant):
            errors.append("Invalid relevant_criteria")
        if not text(entry.get("recommendation_reason")):
            errors.append("Missing recommendation_reason")
        if not isinstance(entry.get("limitations"), list) or any(not isinstance(v, str) for v in entry["limitations"]):
            errors.append("limitations must be an array of strings")
        if errors:
            group = "invalid"
        else:
            v = candidate["validation"]
            # Label the candidate's verification state. Do not approve or reject
            # the agent's recommendation based on a new Python ranking policy.
            group = ("fully_verified" if v["fully_verified"] else
                     "structurally_valid_only" if v["structure_passed"] else "unverified")
        entry.update(candidate_verification_status=group, format_errors=errors)
        groups[group].append(entry)
        recommendation_errors.extend(errors)
    return {
        "annotated": result, "structurally_valid": {"candidates": valid},
        "fully_verified": {"candidates": verified},
        "recommendations": groups,
        "validation": {"candidates": report, "global_errors": global_errors,
                       "recommendation_errors": recommendation_errors, "reviewer_tool_errors": tracker.active_errors(),
                       "reviewer_call_count": tracker.reviewer_call_count,
                       "tool_call_counts": tracker.tool_call_counts},
    }


def collect_retry_errors(products):
    """Collect validation failures for the agent's next attempt."""
    errors = []
    report = products["validation"]

    for error in report["global_errors"]:
        errors.append(f"Global: {error}")

    for error in report["recommendation_errors"]:
        errors.append(f"Recommendation: {error}")

    for error in report["reviewer_tool_errors"]:
        errors.append(f"Reviewer tool: {error}")

    for candidate in report["candidates"]:
        name = candidate.get("name", f"candidate_{candidate['index']}")

        for category in (
            "structure_errors",
            "source_errors",
            "reviewer_errors",
        ):
            for error in candidate[category]:
                errors.append(f"{name} / {category}: {error}")

    return errors

def parse_final(value):
    value = value.strip()
    if value.startswith("```"):
        lines = value.splitlines()
        if len(lines) < 3 or lines[-1].strip() != "```":
            raise ValueError("Unclosed JSON code fence")
        value = "\n".join(lines[1:-1])
    return json.loads(value)


def save_json(path, payload):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
    print(f"[SAVED] {path.resolve()}")


def build_retry_feedback(products):
    """검증 실패 원인을 Agent에게 전달할 메시지로 만든다."""
    validation = products["validation"]
    lines = []

    for row in validation["candidates"]:
        name = row.get("name", f"candidate_{row['index']}")

        for category in (
            "structure_errors",
            "source_errors",
            "reviewer_errors",
        ):
            for error in row.get(category, []):
                lines.append(f"- {name} / {category}: {error}")

    for error in validation.get("global_errors", []):
        lines.append(f"- global: {error}")

    for error in validation.get("recommendation_errors", []):
        lines.append(f"- recommendation: {error}")

    for error in validation.get("reviewer_tool_errors", []):
        lines.append(f"- reviewer_tool: {error}")

    return "\n".join(lines)


MAX_RETRIES = 2


def make_retry_message(errors):
    error_text = "\n".join(f"- {error}" for error in errors)

    return (
        "이전 결과를 Python으로 검증했는데 오류가 발견되었습니다.\n"
        "아래 오류를 해결하기 위해 필요한 추가 조사를 수행하세요.\n\n"
        f"[검증 실패 목록]\n{error_text}\n\n"
        "source가 summary_only 또는 summary_unmatched이면 "
        "검색 요약만으로는 검증에 통과할 수 없습니다. "
        "read_page로 실제 페이지 본문을 확인하고 원문을 인용하세요. "
        "본문을 확인할 수 없으면 다른 출처를 찾거나 "
        "해당 평가를 unknown으로 유지하세요. "
        "평가를 수정했다면 review_evidence로 다시 검토받으세요. "
        "Reviewer가 검토한 status, evidence_strength, reason, "
        "quote, source_url을 최종 결과에서 임의로 변경하지 마세요. "
        "최종 결과는 기존 형식의 전체 JSON으로 반환하세요."
    )

async def main(
    scenario: str,
    user_request: str | None = None,
):
    start_time = time.perf_counter()

    main_llm_usage_event_count = 0
    main_gemini_input_tokens = 0
    main_gemini_output_tokens = 0
    main_gemini_total_tokens = 0

    import validation
    from dotenv import load_dotenv
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    load_dotenv(dotenv_path=Path(__file__).with_name(".env"))

    from agent import root_agent
    from tools import collected_sources, verify_source_quote

    collected_sources.clear()

    output_dir = Path(__file__).with_name("results")
    output_dir.mkdir(exist_ok=True)

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    service = InMemorySessionService()

    await service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )

    runner = Runner(
        agent=root_agent,
        app_name=APP_NAME,
        session_service=service,
    )

    GOALS = {
    "S2": (
        "서울 인사동에서 차를 마시고 주변 산책이나 "
        "전시·공예 공간을 함께 즐길 수 있는 찻집을 추천해주세요."
    ),
    "S3": (
        "서울 인사동에서 편안히 쉬거나 친구와 대화하며 "
        "차를 마실 수 있는 찻집을 추천해주세요."
    ),
    "S4": (
        "서울 인사동에서 외국인이 한국차를 배우거나 "
        "직접 다도 체험을 할 수 있는 찻집을 추천해주세요. "
        "영어 설명 또는 영어 체험 지원은 필수 조건입니다."
    ),
    "S5": (
        "서울 인사동에서 전문적인 차 설명이나 "
        "안내형 비교 시음을 경험할 수 있는 찻집을 추천해주세요."
    ),
    "S3+S5": (
    "서울 인사동에서 친구와 차분히 대화할 수 있고, "
    "마시는 차에 관해 전문적인 설명도 받을 수 있는 "
    "찻집을 추천해주세요."
    ),
    }

    if scenario not in GOALS:
        raise ValueError(
            f"지원하지 않는 scenario입니다: {scenario}. "
            f"가능한 값: {', '.join(GOALS)}"
        )


    if user_request is not None:
        if not isinstance(user_request, str) or not user_request.strip():
            raise ValueError(
                "user_request는 비어 있지 않은 문자열이어야 합니다."
            )
        request_text = user_request.strip()
    else:
        request_text = GOALS[scenario]

    goal = (
        f"현재 사용자 시나리오는 {scenario}입니다. "
        + request_text
        + " 모든 후보를 8개 criterion으로 평가하고, "
        + "최종 추천은 현재 사용자 요청의 조건을 기준으로 결정해주세요. "
        + "모든 평가는 Principle에 따라 수행해주세요."
    )

    message = types.Content(
        role="user",
        parts=[types.Part(text=goal)],
    )

    tracker = ReviewTracker()

    validators = {
        name: getattr(validation, name)
        for name in (
            "validate_criteria",
            "validate_evaluation_values",
            "validate_evidence",
            "validate_candidate_identity",
            "validate_english_support",
            "validate_source_verification",
        )
    }

    raw = None
    products = None
    final_text = None
    runtime_error = None
    final_errors = []
    attempt_log = []

    for attempt in range(MAX_RETRIES + 1):
        print(f"\n[ATTEMPT] {attempt + 1}/{MAX_RETRIES + 1}")

        final_text = None

        try:
            async for event in runner.run_async(
                user_id=USER_ID,
                session_id=SESSION_ID,
                new_message=message,
            ):
                usage = getattr(event, "usage_metadata", None)

                if usage is not None:
                    main_llm_usage_event_count += 1

                    input_tokens = (
                        getattr(
                            usage,
                            "prompt_token_count",
                            0,
                        )
                        or 0
                    )

                    output_tokens = (
                        getattr(
                            usage,
                            "candidates_token_count",
                            None,
                        )
                        or getattr(
                            usage,
                            "response_token_count",
                            0,
                        )
                        or 0
                    )

                    total_tokens = (
                        getattr(
                            usage,
                            "total_token_count",
                            0,
                        )
                        or 0
                    )

                    main_gemini_input_tokens += input_tokens
                    main_gemini_output_tokens += output_tokens
                    main_gemini_total_tokens += total_tokens

                for call in event.get_function_calls() or []:
                    print(f"[TOOL CALL] {call.name}")
                    tracker.call(call)

                for response in event.get_function_responses() or []:
                    print(f"[TOOL RESULT] {response.name}")
                    tracker.response(response)

                if event.is_final_response():
                    parts = (
                        getattr(event.content, "parts", None) or []
                    )

                    content = "".join(
                        p.text
                        for p in parts
                        if isinstance(getattr(p, "text", None), str)
                    )

                    if content.strip():
                        final_text = content

        except Exception as exc:
            runtime_error = f"{type(exc).__name__}: {exc}"
            final_errors = [f"Runtime error: {runtime_error}"]
            print(f"[RUN FAILED] {runtime_error}")
            attempt_log.append({
                "attempt": attempt + 1,
                "errors": final_errors.copy(),
            })
            break

        if final_text is not None:
            (
                output_dir
                / f"final_text_attempt{attempt + 1}_{run_id}.txt"
            ).write_text(final_text, encoding="utf-8")

        try:
            if final_text is None:
                raise ValueError("No final JSON response")

            raw = parse_final(final_text)

            products = process_result(
                raw,
                tracker,
                validators,
                verify_source_quote,
            )

            final_errors = collect_retry_errors(products)

            if tracker.pending:
                final_errors.append(
                    f"Reviewer calls still pending: {len(tracker.pending)}"
                )

        except (ValueError, TypeError, KeyError) as exc:
            raw = None
            products = None
            final_errors = [
                f"JSON parsing or validation failed: "
                f"{type(exc).__name__}: {exc}"
            ]

        attempt_log.append({
            "attempt": attempt + 1,
            "errors": final_errors.copy(),
        })

        print(
            f"[ATTEMPT RESULT] "
            f"{len(final_errors)} verification issue(s)"
        )

        if not final_errors:
            print("[VERIFIED] All validation checks passed")
            break

        for error in final_errors:
            print(f"[VALIDATION ISSUE] {error}")

        if attempt == MAX_RETRIES:
            print("[RETRY LIMIT] Maximum retries reached")
            break

        # Allow corrected Reviewer calls to replace previous failures.
        tracker.errors.clear()

        message = types.Content(
            role="user",
            parts=[
                types.Part(
                    text=make_retry_message(final_errors)
                )
            ],
        )

    # Save all tool histories and sources.
    save_json(
        output_dir / f"sources_{run_id}.json",
        collected_sources,
    )

    save_json(
        output_dir / f"reviewer_{run_id}.json",
        {
            "history": tracker.history,
            "errors": tracker.errors,
            "pending_count": len(tracker.pending),
            "tool_call_counts": tracker.tool_call_counts,
            "reviewer_call_count": tracker.reviewer_call_count,
            "runtime_error": runtime_error,
            "attempts": attempt_log,
        },
    )

    save_json(
        output_dir / f"attempts_{run_id}.json",
        attempt_log,
    )

    if raw is not None:
        save_json(output_dir / f"raw_{run_id}.json", raw)

    if products is None:
        save_json(
            output_dir / f"validation_{run_id}.json",
            {
                "global_errors": final_errors,
                "runtime_error": runtime_error,
            },
        )

        end_time = time.perf_counter()
        response_time_sec = end_time - start_time

        benchmark_metrics = {
            "response_time_sec": round(response_time_sec, 3),
            "main_llm_usage_event_count": main_llm_usage_event_count,
            "main_gemini_input_tokens": main_gemini_input_tokens,
            "main_gemini_output_tokens": main_gemini_output_tokens,
            "main_gemini_total_tokens": main_gemini_total_tokens,
            "reviewer_call_count": tracker.reviewer_call_count,
            "search_call_count": tracker.tool_call_counts.get("search_places", 0),
            "page_read_count": tracker.tool_call_counts.get("read_page", 0),
            "retry_count": max(0, len(attempt_log) - 1),
            "execution_success": False,
            "runtime_error": runtime_error,
            "final_error_count": len(final_errors),
        }

        save_json(
            output_dir / f"benchmark_metrics_{run_id}.json",
            benchmark_metrics,
        )

        print(f"[RESPONSE TIME] {response_time_sec:.3f} sec")

        return 1

    if runtime_error:
        products["validation"]["global_errors"].append(
            runtime_error
        )

        for candidate in products["annotated"].get("candidates", []):
            if isinstance(candidate, dict):
                candidate.get("validation", {})[
                    "fully_verified"
                ] = False

        products["fully_verified"] = {"candidates": []}

        for recommendation in products["recommendations"][
            "fully_verified"
        ]:
            recommendation["candidate_verification_status"] = (
                "unverified"
            )
            products["recommendations"]["unverified"].append(
                recommendation
            )

        products["recommendations"]["fully_verified"] = []

        for row in products["validation"]["candidates"]:
            row["fully_verified"] = False
            row["passed"] = False

    for label, payload in products.items():
        save_json(
            output_dir / f"{label}_{run_id}.json",
            payload,
        )

    for row in products["validation"]["candidates"]:
        print(
            f"[CANDIDATE] {row.get('name', row['index'])}: "
            f"structure={row['structure_passed']} "
            f"source={row['source_passed']} "
            f"reviewer={row['reviewer_passed']} "
            f"fully_verified={row['fully_verified']}"
        )

        for category in (
            "structure_errors",
            "source_errors",
            "reviewer_errors",
        ):
            for error in row[category]:
                print(f"[{category.upper()}] {error}")

    print(
        "[RECOMMENDATION GROUPS]",
        {
            key: len(value)
            for key, value in products["recommendations"].items()
        },
    )

    # Show only fully verified recommendations as verified.
    verified_recs = products["recommendations"]["fully_verified"]

    print("\n[VERIFIED RECOMMENDATIONS]")

    if verified_recs:
        for rec in verified_recs:
            print(f"{rec['rank']}. {rec['place_name']}")
            print(f"   Reason: {rec['recommendation_reason']}")
    else:
        print("No fully verified recommendations.")

    # Show recommendations that did not pass all checks separately.
    pending_recs = (
        products["recommendations"]["structurally_valid_only"]
        + products["recommendations"]["unverified"]
    )

    print("\n[NOT FULLY VERIFIED]")

    if pending_recs:
        for rec in pending_recs:
            print(f"- {rec['place_name']}")
            print(f"  Status: {rec['candidate_verification_status']}")
    else:
        print("None.")



    if isinstance(raw, dict):
        summary = raw.get("recommendation_summary", {})

        if isinstance(summary, dict):
            print(
                "[RECOMMENDATION STATUS]",
                summary.get("status", "unknown")
            )
            print(
                "[RECOMMENDATION REASON]",
                summary.get("reason", "Not provided")
            )
            print(
                "[UNMET REQUIREMENTS]",
                summary.get("unmet_requirements", [])
            )


    print("[TOOL USAGE]", tracker.tool_call_counts)
    print("[REVIEWER CALL COUNT]", tracker.reviewer_call_count)

    end_time = time.perf_counter()
    response_time_sec = end_time - start_time

    execution_success = not bool(final_errors or runtime_error)

    benchmark_metrics = {
        "response_time_sec": round(response_time_sec, 3),

        "main_llm_usage_event_count":
            main_llm_usage_event_count,

        "main_gemini_input_tokens":
            main_gemini_input_tokens,

        "main_gemini_output_tokens":
            main_gemini_output_tokens,

        "main_gemini_total_tokens":
            main_gemini_total_tokens,

        "reviewer_call_count":
            tracker.reviewer_call_count,

        "search_call_count":
            tracker.tool_call_counts.get(
                "search_places", 0
            ),

        "page_read_count":
            tracker.tool_call_counts.get(
                "read_page", 0
            ),

        "retry_count":
            max(0, len(attempt_log) - 1),

        "execution_success":
            execution_success,

        "runtime_error":
            runtime_error,

        "final_error_count":
            len(final_errors),
    }

    save_json(
        output_dir / f"benchmark_metrics_{run_id}.json",
        benchmark_metrics,
    )

    print(
        f"[RESPONSE TIME] "
        f"{response_time_sec:.3f} sec"
    )

    return 1 if final_errors or runtime_error else 0


if __name__ == "__main__":
    scenario = input(
        "시나리오를 입력하세요 (S2/S3/S4/S5/S3+S5): "
    ).strip().upper()

    if not scenario:
        raise ValueError("시나리오가 비어 있습니다.")

    user_request = input(
        "Benchmark 사용자 요청을 입력하세요: "
    ).strip()

    raise SystemExit(
        asyncio.run(
            main(
                scenario=scenario,
                user_request=user_request,
            )
        )
    )