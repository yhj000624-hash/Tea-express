from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean


ROOT = Path("benchmark")
RUN_LOG = ROOT / "benchmark_run_log.csv"
SCORING_DIR = ROOT / "external_scoring" / "final"
VERSION_SCORING = SCORING_DIR / "external_scoring_by_version.csv"
CASE_SCORING = SCORING_DIR / "external_scoring_by_case_version.csv"
OUTPUT = ROOT / "V1_V4_BENCHMARK_REPORT.md"
VERSIONS = ("V1", "V2", "V3", "V4")
CASES = ("B1", "B2", "B3", "B4", "B5")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def number(value: str) -> float | None:
    value = (value or "").strip()
    if not value or value.upper() == "N/A":
        return None
    return float(value)


def average(rows: list[dict[str, str]], column: str) -> float | None:
    values = [number(row.get(column, "")) for row in rows]
    measured = [value for value in values if value is not None]
    return mean(measured) if measured else None


def is_success(row: dict[str, str]) -> bool:
    return row.get("execution_success", "").strip().lower() == "true"


def fmt(value: float | None, digits: int = 3) -> str:
    return "N/A" if value is None else f"{value:,.{digits}f}"


def integer(value: str) -> int:
    return int(float(value))


def main() -> None:
    runs = read_csv(RUN_LOG)
    if len(runs) != 20:
        raise SystemExit(f"Expected 20 benchmark runs, found {len(runs)}")

    keys = [(row["version"], row["case_id"]) for row in runs]
    if len(set(keys)) != 20:
        raise SystemExit("Duplicate or missing version-case combinations in run log")

    version_scores = {
        row["version"]: row for row in read_csv(VERSION_SCORING)
    }
    case_scores = {
        (row["version"], row["case_id"]): row
        for row in read_csv(CASE_SCORING)
    }
    run_map = {(row["version"], row["case_id"]): row for row in runs}

    by_version: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in runs:
        by_version[row["version"]].append(row)

    performance_rows: list[str] = []
    external_rows: list[str] = []

    for version in VERSIONS:
        rows = by_version[version]
        successes = [row for row in rows if is_success(row)]
        score = version_scores[version]
        supported_cases = sum(
            integer(case_scores[(version, case)]["supported_pass_count"]) > 0
            for case in CASES
            if (version, case) in case_scores
        )

        performance_rows.append(
            "| " + " | ".join([
                version,
                f"{len(successes)}/5 ({len(successes) / 5:.0%})",
                fmt(average(rows, "response_time_sec")),
                fmt(average(successes, "response_time_sec")),
                fmt(average(rows, "llm_usage_event_count"), 1),
                fmt(average(rows, "gemini_total_tokens"), 1),
                fmt(average(rows, "search_call_count"), 1),
                fmt(average(rows, "page_read_count"), 1),
            ]) + " |"
        )

        external_rows.append(
            "| " + " | ".join([
                version,
                score["recommendation_count"],
                f'{score["supported_pass_count"]} '
                f'({float(score["supported_pass_rate"]):.1%})',
                f'{score["unsupported_pass_count"]} '
                f'({float(score["unsupported_pass_rate"]):.1%})',
                f'{score["requirement_fail_count"]} '
                f'({float(score["requirement_fail_rate"]):.1%})',
                f"{supported_cases}/5 ({supported_cases / 5:.0%})",
            ]) + " |"
        )

    case_rows: list[str] = []
    for case in CASES:
        cells = [case]
        for version in VERSIONS:
            run = run_map[(version, case)]
            if not is_success(run):
                cells.append("Execution failure")
                continue
            score = case_scores.get((version, case))
            if score is None:
                cells.append("No scored output")
                continue
            supported = score["supported_pass_count"]
            total = score["recommendation_count"]
            status = "Partial" if run.get("pipeline_status") == "partial" else "Success"
            cells.append(f"{status}; {supported}/{total} supported")
        case_rows.append("| " + " | ".join(cells) + " |")

    report = f"""# Tea-Express V1–V4 Benchmark Report

## 1. Experimental design

- Architectures: V1 Hybrid, V2 Workflow-based, V3 Single-Agent, V4 Multi-Agent
- Test set: five meaning-equivalent cases across Easy, Medium, and Hard difficulty
- Runs: 5 cases × 4 versions = 20 runs
- Smoke tests: excluded from benchmark aggregates
- Failed executions: retained as benchmark outcomes; validation rules were not weakened
- External scoring: recommendation-level scoring based on common requirements defined before evaluation
- `SUPPORTED_PASS`: all applicable requirements supported by externally inspected evidence
- `UNSUPPORTED_PASS`: no direct contradiction, but at least one requirement remained unknown
- `REQUIREMENT_FAIL`: at least one requirement was directly contradicted

## 2. Performance and efficiency

| Version | Non-error execution | Avg time, all runs (sec) | Avg time, successful runs (sec) | Avg usage events | Avg total tokens | Avg search calls | Avg page reads |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(performance_rows)}

The all-run response-time average includes early failures. Therefore, a short average must not be interpreted as successful efficiency without considering execution success. LLM usage events are instrumentation events and are not assumed to equal actual API calls.

## 3. External requirement satisfaction

| Version | Scored recommendations | Supported Pass | Unsupported Pass | Requirement Fail | Cases with ≥1 Supported Pass |
|---|---:|---:|---:|---:|---:|
{chr(10).join(external_rows)}

These rates are conditional on recommendations actually produced. Execution failures are reported separately and are not included in the recommendation-level denominator.

## 4. Case-level comparison

| Case | V1 | V2 | V3 | V4 |
|---|---|---|---|---|
{chr(10).join(case_rows)}

## 5. Findings

### V1 — fastest and most stable high-recall baseline

V1 completed all five cases and had the lowest successful-run latency. It produced 41 recommendations, giving broad coverage, but only 48.8% were externally supported passes. Its 39.0% unsupported-pass rate and 12.2% requirement-fail rate show that output volume came with weaker precision.

### V2 — high workflow cost with low robustness

V2 completed only two of five cases. It averaged the most search calls and produced seven scorable recommendations, of which one was a supported pass. Strict workflow validation correctly stopped invalid intermediate results, but the architecture was fragile and expensive relative to its externally supported output.

### V3 — strongest reliability–quality balance, at high token cost

V3 completed all five cases, produced no externally contradicted recommendation, and achieved a 63.6% supported-pass rate. Four of five cases produced at least one supported recommendation. This was the strongest overall quality and coverage result, but it required by far the most observed tokens and often used reviewer-driven retries.

### V4 — highest conditional precision, but limited coverage

Both recommendations produced by V4 were supported passes. V4 produced non-error results in only two of five cases, and both ended with a partial pipeline status; the other runs failed because of validation or search-budget limits. Its 100% recommendation-level supported-pass rate therefore reflects strong selectivity on a very small output set, not broad end-to-end reliability.

## 6. Recommended configuration by use case

| Situation | Recommended version | Rationale |
|---|---|---|
| Fast exploratory search or candidate discovery | V1 | Lowest latency, 100% execution success, broadest output coverage |
| Evidence-sensitive final recommendations | V3 | Best balance of execution reliability, supported-pass rate, and case coverage |
| High-precision selective output where abstention/failure is acceptable | V4 | Strong conditional precision, but current budgets and validation reduce coverage |
| Current production default | V3 | Best overall balance of execution reliability, externally supported quality, and case coverage |

For the current benchmark, V3 is the best default when recommendation correctness matters, while V1 is preferable when speed and candidate recall matter more. V4 is promising as a precision-oriented architecture, but it should not replace V3 until its execution-budget and validation failure rate improve without weakening guardrails.

## 7. Limitations

- Each version–case combination was executed once, so run-to-run variance was not measured.
- Web content and business operating status can change over time.
- V3 token metrics cover observed Main Agent usage; Reviewer token usage was not estimated when it was not directly measurable.
- Recommendation-level accuracy cannot be compared without also reporting execution success and output coverage.
- Internal labels such as `fully_verified` or `eligible` were not treated as external ground truth.

## Appendix A. Benchmark queries and external requirements

The following queries and requirements were fixed before external scoring. The same semantic request was applied to all four architectures through version-specific input adapters.

| Case | Difficulty | Scenario | Query |
|---|---|---|---|
| B1 | Easy | S3 | Find a tea-focused place in Insadong, Seoul where I can relax and have a conversation with a friend. |
| B2 | Medium | S2 | Find a tea-focused place in Insadong, Seoul that I can combine with an exhibition, craft, or cultural experience. |
| B3 | Medium | S5 | Find a tea-focused place in Insadong, Seoul where I can explore high-quality loose-leaf tea with knowledgeable guidance or tasting. |
| B4 | Hard | S4 | I am a foreign visitor looking for a tea-focused place in Insadong, Seoul where I can learn about or experience Korean tea culture, with evidence that English guidance or support is available. |
| B5 | Hard | S3+S5 | Find a tea-focused place in Insadong, Seoul where I can have a calm conversation with a friend and also receive knowledgeable guidance about the tea I am drinking. |

### External requirements

| Case | R0 | R1 | R2 | R3 |
|---|---|---|---|---|
| B1 | Tea-focused establishment | Located in Insadong, Seoul | Evidence that the setting is suitable for relaxation and conversation with a companion | N/A |
| B2 | Tea-focused establishment | Located in Insadong, Seoul | Evidence of a connected exhibition, craft, or cultural experience | N/A |
| B3 | Tea-focused establishment | Located in Insadong, Seoul | Evidence of high-quality loose-leaf tea | Evidence of knowledgeable guidance or a tasting experience |
| B4 | Tea-focused establishment | Located in Insadong, Seoul | Evidence of Korean tea learning or hands-on cultural experience | Explicit evidence that English guidance or support is available |
| B5 | Tea-focused establishment | Located in Insadong, Seoul | Evidence of a calm setting suitable for conversation with a friend | Evidence of knowledgeable guidance about the tea being served |

## Appendix B. External scoring decision rules

Each recommendation was assessed using externally inspected evidence rather than the architecture's own `supported`, `fully_verified`, or `eligible` labels.

| Score | Decision rule |
|---|---|
| `SUPPORTED` | An accessible source directly supports the requirement for the named establishment. |
| `UNKNOWN` | Evidence is missing, inaccessible, outdated without current confirmation, based only on a search snippet, or requires weak inference. |
| `CONTRADICTED` | An accessible source directly conflicts with the requirement, including explicit evidence that the establishment is closed when current operation is required. |
| `N/A` | The requirement does not apply to that benchmark case. |

Final recommendation outcomes were calculated as follows:

- `SUPPORTED_PASS`: every applicable requirement was `SUPPORTED`.
- `UNSUPPORTED_PASS`: no requirement was contradicted, but at least one applicable requirement was `UNKNOWN`.
- `REQUIREMENT_FAIL`: at least one applicable requirement was `CONTRADICTED`.
- `ABSTENTION/NO_MATCH`: the system explicitly returned no recommendation; this was kept separate from Unsupported Pass.
- `EXECUTION_FAILURE`: the pipeline failed before producing a final recommendation; this was excluded from recommendation-level scoring but retained in execution metrics.

Additional safeguards:

- A search-result snippet alone was insufficient when its original page could not be inspected.
- An English-language website alone did not prove that English guidance was available.
- Serving tea alone did not prove knowledgeable guidance or a guided tasting.
- Historical evidence did not establish current operation.
- Partial pipeline status and execution success were recorded separately.
"""

    OUTPUT.write_text(report, encoding="utf-8")
    print(f"Runs validated: {len(runs)}")
    print(f"Report created: {OUTPUT.resolve()}")


if __name__ == "__main__":
    main()
