from __future__ import annotations

import argparse
import csv
import json
import re
import zipfile
from pathlib import Path
from typing import Any


RUNS = [
    ("B1", "V1", "V1/collected_candidates_20261221T202849_471141Z.json", "v1"),
    ("B1", "V3", "20261222_054535_720439", "v3"),
    ("B1", "V4", "V4/20261221T205110_511154Z/pipeline_return.json", "v4"),
    ("B2", "V1", "V1/collected_candidates_20261221T205651_566156Z.json", "v1"),
    ("B2", "V2", "V2/20261221T210129_779683Z/final_results.json", "v2"),
    ("B2", "V3", "20261222_060647_855157", "v3"),
    ("B3", "V1", "V1/collected_candidates_20261221T211920_437935Z.json", "v1"),
    ("B3", "V2", "V2/20261221T212036_635915Z/final_results.json", "v2"),
    ("B3", "V3", "20261222_062547_105524", "v3"),
    ("B4", "V1", "V1/collected_candidates_20261221T213308_944214Z.json", "v1"),
    ("B4", "V3", "20261222_063914_862652", "v3"),
    ("B4", "V4", "V4/20261221T214402_335744Z/pipeline_return.json", "v4"),
    ("B5", "V1", "V1/collected_candidates_20261221T214805_901522Z.json", "v1"),
    ("B5", "V3", "20261222_065527_768773", "v3"),
]


class Bundle:
    def __init__(self, path: Path):
        self.zf = zipfile.ZipFile(path)
        self.names = {name.replace("\\", "/"): name for name in self.zf.namelist()}

    def read_json(self, normalized_name: str) -> Any:
        raw_name = self.names.get(normalized_name)
        if raw_name is None:
            raise FileNotFoundError(normalized_name)
        return json.loads(self.zf.read(raw_name).decode("utf-8-sig"))

    def find_one(self, pattern: str) -> str:
        matches = [name for name in self.names if re.fullmatch(pattern, name)]
        if len(matches) != 1:
            raise RuntimeError(f"Expected one match for {pattern!r}, found {matches}")
        return matches[0]


def ordered_v2_candidates(data: dict[str, Any]) -> list[dict[str, Any]]:
    candidates = data.get("candidates", [])
    by_id = {candidate.get("candidate_id"): candidate for candidate in candidates}
    ranking = data.get("ranking_after_follow_up") or []
    ordered = [by_id[candidate_id] for candidate_id in ranking if candidate_id in by_id]
    return ordered or candidates


def extract_candidates(bundle: Bundle, locator: str, kind: str) -> list[dict[str, Any]]:
    if kind == "v1":
        return bundle.read_json(locator).get("candidates", [])

    if kind == "v2":
        return ordered_v2_candidates(bundle.read_json(locator))

    if kind == "v4":
        return bundle.read_json(locator).get("ranked_candidates", [])

    if kind == "v3":
        recommendation_path = bundle.find_one(rf"V3/recommendations_{locator}\.json")
        verified_path = bundle.find_one(rf"V3/fully_verified_{locator}\.json")
        recommendation_data = bundle.read_json(recommendation_path)
        verified_data = bundle.read_json(verified_path)

        recommended_names = [
            item.get("place_name")
            for item in recommendation_data.get("fully_verified", [])
        ]
        candidates_by_name = {
            candidate.get("name"): candidate
            for candidate in verified_data.get("candidates", [])
        }
        return [
            candidates_by_name[name]
            for name in recommended_names
            if name in candidates_by_name
        ]

    raise ValueError(kind)


def evidence_nodes(value: Any) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            url = node.get("source_url")
            if isinstance(url, str) and url.strip():
                quote = node.get("quote") or node.get("content") or node.get("reason") or ""
                found.append({
                    "criterion": str(node.get("criterion") or node.get("field") or ""),
                    "quote": str(quote).strip(),
                    "url": url.strip(),
                    "verification": str(node.get("source_verification_status") or ""),
                })
            for child in node.values():
                visit(child)
        elif isinstance(node, list):
            for child in node:
                visit(child)

    visit(value)
    unique: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in found:
        key = (item["url"], item["quote"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def candidate_evidence(candidate: dict[str, Any]) -> list[dict[str, str]]:
    selected = {
        key: candidate.get(key)
        for key in (
            "evidence",
            "follow_up_evidence",
            "assessments",
            "evaluations",
            "visit_info",
        )
        if key in candidate
    }
    return evidence_nodes(selected)


def safe_name(text: str) -> str:
    normalized = re.sub(r"[^0-9A-Za-z가-힣_-]+", "_", text).strip("_")
    return normalized[:60] or "unnamed"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", dest="zip_path", type=Path)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("benchmark/external_scoring"),
    )
    args = parser.parse_args()

    zip_path = args.zip_path
    if zip_path is None:
        matches = sorted(Path("benchmark").glob("external_scoring_inputs_*.zip"))
        if not matches:
            raise SystemExit("No external_scoring_inputs_*.zip found in benchmark/")
        zip_path = matches[-1]

    output_dir = args.output_dir
    packet_dir = output_dir / "evidence_packets"
    packet_dir.mkdir(parents=True, exist_ok=True)

    bundle = Bundle(zip_path)
    cases_data = bundle.read_json("config/benchmark_cases.json")
    cases = {item["id"]: item for item in cases_data["test_cases"]}

    rows: list[dict[str, str]] = []
    expected_counts: dict[tuple[str, str], int] = {}

    for case_id, version, locator, kind in RUNS:
        case = cases[case_id]
        candidates = extract_candidates(bundle, locator, kind)
        expected_counts[(case_id, version)] = len(candidates)

        for rank, candidate in enumerate(candidates, 1):
            name = str(candidate.get("name") or candidate.get("place_name") or "")
            address = str(candidate.get("address") or "")
            evidence = candidate_evidence(candidate)
            packet_name = f"{case_id}_{version}_{rank:02d}_{safe_name(name)}.txt"
            packet_path = packet_dir / packet_name

            requirements = case["requirements"]
            lines = [
                f"CASE: {case_id} ({case['difficulty']})",
                f"VERSION: {version}",
                f"RANK: {rank}",
                f"NAME: {name}",
                f"ADDRESS: {address or 'N/A'}",
                f"QUERY: {case['query']}",
                "",
                "REQUIREMENTS",
            ]
            lines.extend(f"{key}: {value}" for key, value in requirements.items())
            lines.extend(["", "SAVED EVIDENCE (not ground truth)"])
            if not evidence:
                lines.append("No source-linked evidence was extracted.")
            for index, item in enumerate(evidence, 1):
                lines.extend([
                    "",
                    f"[{index}] criterion/field: {item['criterion'] or 'N/A'}",
                    f"verification label: {item['verification'] or 'N/A'}",
                    f"URL: {item['url']}",
                    f"QUOTE: {item['quote'][:1200] or 'N/A'}",
                ])
            packet_path.write_text("\n".join(lines), encoding="utf-8")

            urls = list(dict.fromkeys(item["url"] for item in evidence))
            row = {
                "case_id": case_id,
                "difficulty": case["difficulty"],
                "version": version,
                "rank": str(rank),
                "recommendation_name": name,
                "address": address,
                "R0": "",
                "R1": "",
                "R2": "",
                "R3": "" if "R3" in requirements else "N/A",
                "final_outcome": "",
                "evidence_packet": str(packet_path.as_posix()),
                "source_urls": " | ".join(urls),
                "manual_notes": "",
            }
            rows.append(row)

    sheet_path = output_dir / "external_scoring_sheet.csv"
    fieldnames = list(rows[0])
    with sheet_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    count_path = output_dir / "extracted_counts.csv"
    with count_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "version", "recommendation_count"])
        for (case_id, version), count in expected_counts.items():
            writer.writerow([case_id, version, count])

    print(f"ZIP: {zip_path}")
    print(f"Scoring rows: {len(rows)}")
    print(f"Sheet: {sheet_path.resolve()}")
    print(f"Evidence packets: {packet_dir.resolve()}")
    print("Fill only R0-R3 and manual_notes. Leave final_outcome blank for now.")


if __name__ == "__main__":
    main()
