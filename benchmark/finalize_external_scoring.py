from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path


ALLOWED_SCORES = {"SUPPORTED", "UNKNOWN", "CONTRADICTED", "N/A"}
REQUIREMENT_COLUMNS = ("R0", "R1", "R2", "R3")


def normalized(value: str | None) -> str:
    return (value or "").strip().upper()


def classify(row: dict[str, str]) -> str:
    scores = [normalized(row.get(column)) for column in REQUIREMENT_COLUMNS]
    applicable = [score for score in scores if score != "N/A"]

    if "CONTRADICTED" in applicable:
        return "REQUIREMENT_FAIL"
    if applicable and all(score == "SUPPORTED" for score in applicable):
        return "SUPPORTED_PASS"
    if "UNKNOWN" in applicable:
        return "UNSUPPORTED_PASS"
    raise ValueError("No applicable requirements were found")


def validate_rows(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    for index, row in enumerate(rows, start=2):
        identity = (
            f"row {index} "
            f"({row.get('case_id', '?')} / {row.get('version', '?')} / "
            f"{row.get('recommendation_name', '?')})"
        )
        for column in REQUIREMENT_COLUMNS:
            score = normalized(row.get(column))
            if not score:
                errors.append(f"{identity}: {column} is blank")
            elif score not in ALLOWED_SCORES:
                errors.append(
                    f"{identity}: {column}={score!r} is invalid; "
                    f"use one of {sorted(ALLOWED_SCORES)}"
                )
    return errors


def summarize(
    rows: list[dict[str, str]],
    group_columns: tuple[str, ...],
) -> list[dict[str, str]]:
    groups: dict[tuple[str, ...], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        groups[tuple(row[column] for column in group_columns)].append(row)

    summary: list[dict[str, str]] = []
    for key in sorted(groups):
        group = groups[key]
        total = len(group)
        counts = {
            outcome: sum(row["final_outcome"] == outcome for row in group)
            for outcome in (
                "SUPPORTED_PASS",
                "UNSUPPORTED_PASS",
                "REQUIREMENT_FAIL",
            )
        }
        result = dict(zip(group_columns, key))
        result.update({
            "recommendation_count": str(total),
            "supported_pass_count": str(counts["SUPPORTED_PASS"]),
            "supported_pass_rate": f"{counts['SUPPORTED_PASS'] / total:.6f}",
            "unsupported_pass_count": str(counts["UNSUPPORTED_PASS"]),
            "unsupported_pass_rate": f"{counts['UNSUPPORTED_PASS'] / total:.6f}",
            "requirement_fail_count": str(counts["REQUIREMENT_FAIL"]),
            "requirement_fail_rate": f"{counts['REQUIREMENT_FAIL'] / total:.6f}",
        })
        summary.append(result)
    return summary


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sheet",
        type=Path,
        default=Path("benchmark/external_scoring/external_scoring_sheet.csv"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("benchmark/external_scoring/final"),
    )
    args = parser.parse_args()

    with args.sheet.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    if not rows:
        raise SystemExit("The scoring sheet contains no rows")

    errors = validate_rows(rows)
    if errors:
        print("Scoring validation failed:")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    for row in rows:
        for column in REQUIREMENT_COLUMNS:
            row[column] = normalized(row[column])
        row["final_outcome"] = classify(row)

    completed_path = args.output_dir / "external_scoring_completed.csv"
    version_path = args.output_dir / "external_scoring_by_version.csv"
    case_version_path = args.output_dir / "external_scoring_by_case_version.csv"

    write_csv(completed_path, rows)
    write_csv(version_path, summarize(rows, ("version",)))
    write_csv(case_version_path, summarize(rows, ("case_id", "version")))

    print(f"Validated scoring rows: {len(rows)}")
    print(f"Completed scoring: {completed_path.resolve()}")
    print(f"Version summary: {version_path.resolve()}")
    print(f"Case-version summary: {case_version_path.resolve()}")
    print(
        "Note: these summaries cover produced recommendations only; "
        "execution failures remain separate benchmark outcomes."
    )


if __name__ == "__main__":
    main()
