import json
from pathlib import Path

from tools import collected_sources, verify_source_quote
from validation import (
    validate_criteria,
    validate_evaluation_values,
    validate_evidence,
    validate_candidate_identity,
    validate_english_support,
    validate_source_verification,
)

output_dir = Path(__file__).with_name("results")
run_id = "20261010_090139"

with open(
    output_dir / f"raw_{run_id}.json",
    encoding="utf-8",
) as file:
    result = json.load(file)

with open(
    output_dir / f"sources_{run_id}.json",
    encoding="utf-8",
) as file:
    sources = json.load(file)

collected_sources.clear()
collected_sources.update(sources)

valid_candidates = []
fully_verified_candidates = []
report = []

for candidate in result.get("candidates", []):
    evaluations = candidate.get("evaluations", [])

    for evaluation in evaluations:
        evaluation.update(
            verify_source_quote(
                evaluation.get("source_url"),
                evaluation.get("quote"),
            )
        )

    english_support = candidate.get("english_support", {})

    if isinstance(english_support, dict):
        for evidence in english_support.get("evidence", []):
            if isinstance(evidence, dict):
                evidence.update(
                    verify_source_quote(
                        evidence.get("source_url"),
                        evidence.get("quote"),
                    )
                )

    criteria = [
        evaluation["criterion"]
        for evaluation in evaluations
    ]

    structure_errors = validate_criteria(criteria)
    structure_errors += validate_evaluation_values(evaluations)
    structure_errors += validate_evidence(evaluations)
    structure_errors += validate_candidate_identity(candidate)
    structure_errors += validate_english_support(candidate)

    source_errors = validate_source_verification(candidate)

    structure_passed = not structure_errors
    source_passed = not source_errors

    candidate["validation"] = {
        "structure_passed": structure_passed,
        "source_passed": source_passed,
        "fully_verified": structure_passed and source_passed,
        "structure_errors": structure_errors,
        "source_errors": source_errors,
    }

    report.append({
        "name": candidate.get("name"),
        **candidate["validation"],
    })

    if structure_passed:
        valid_candidates.append(candidate)

    if structure_passed and source_passed:
        fully_verified_candidates.append(candidate)

    print(
        candidate.get("name"),
        "| structure:", structure_passed,
        "| source:", source_passed,
    )

files_to_save = {
    f"rechecked_structurally_valid_{run_id}.json": {
        "candidates": valid_candidates
    },
    f"rechecked_fully_verified_{run_id}.json": {
        "candidates": fully_verified_candidates
    },
    f"rechecked_validation_{run_id}.json": report,
}

for filename, data in files_to_save.items():
    with open(output_dir / filename, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

print("\nOriginal candidates:", len(result.get("candidates", [])))
print("Structurally valid:", len(valid_candidates))
print("Fully verified:", len(fully_verified_candidates))
print("OFFLINE RECHECK COMPLETE")