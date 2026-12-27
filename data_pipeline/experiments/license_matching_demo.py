"""Read-only public-data identity matching experiment; no database or API writes."""

import argparse
import csv
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

DATA_DIR = Path("data_pipeline/data/processed")


def normalize_name(value: str) -> str:
    """Normalize character width, casing, punctuation and whitespace."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())


def address_key(value: str) -> tuple | None:
    """Extract Seoul district, road/dong, mountain flag and building/lot number.

    Discard floor/unit text only for building-level comparison. A shared
    building address alone is not sufficient evidence for identity.
    """
    value = unicodedata.normalize("NFKC", value).strip()
    match = re.match(
        r"^(?:서울특별시|서울시|서울)\s+(\S+구)\s+([^\s,()]+)\s+"
        r"(산\s*)?(\d+(?:-\d+)?)(?=\s|[,()]|$)",
        value,
    )
    if not match:
        return None
    return tuple(normalize_name(part or "") for part in match.groups())


def read_csv(path: Path, required: set[str]) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing required fields: {path}")
        return list(reader)


def compare_sources(sbiz: list[dict], licenses: list[dict]) -> list[dict]:
    """Collect exact, ambiguous and diagnostic pairs, without declaring matches."""
    pairs = []

    for a in sbiz:
        names = {
            normalize_name(a["상호명"]),
            normalize_name(a["상호명"] + a["지점명"]),
        } - {""}
        for b in licenses:
            target = normalize_name(b["사업장명"])
            if not names or not target:
                continue

            score = max(SequenceMatcher(None, name, target).ratio() for name in names)
            matching, conflicting = [], []
            for label, field in (
                ("road", "도로명주소"), ("jibun", "지번주소")
            ):
                first, second = address_key(a[field]), address_key(b[field])
                if first is not None and second is not None:
                    (matching if first == second else conflicting).append(label)

            exact_name = target in names
            if exact_name and matching:
                status = "address_conflict" if conflicting else "exact_candidate"
            elif matching:
                status = "same_address_review"
            elif exact_name:
                status = "name_only_review"
            else:
                continue

            pairs.append({
                "sbiz_id": a["상가업소번호"],
                "sbiz_name": a["상호명"],
                "sbiz_branch": a["지점명"],
                "license_id": b["개방자치단체코드"].strip() + ":" + b["관리번호"].strip(),
                "license_name": b["사업장명"],
                "sbiz_road_address": a["도로명주소"],
                "license_road_address": b["도로명주소"],
                "sbiz_jibun_address": a["지번주소"],
                "license_jibun_address": b["지번주소"],
                "sbiz_floor": a.get("층정보", ""),
                "sbiz_unit": a.get("호정보", ""),
                "name_similarity": round(score, 4),
                "matching_address_fields": "|".join(matching),
                "conflicting_address_fields": "|".join(conflicting),
                "status": status,
            })

    exact = [p for p in pairs if p["status"] == "exact_candidate"]
    sbiz_counts = Counter(p["sbiz_id"] for p in exact)
    license_counts = Counter(p["license_id"] for p in exact)

    for pair in exact:
        if sbiz_counts[pair["sbiz_id"]] == 1 and license_counts[pair["license_id"]] == 1:
            pair["status"] = "exact_unique_candidate"
        else:
            pair["status"] = "ambiguous_exact"

    return pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sbiz-path", type=Path, default=DATA_DIR / "sbiz_tea_candidates_seoul.csv")
    parser.add_argument("--license-path", type=Path, default=DATA_DIR / "seoul_tea_licenses.csv")
    parser.add_argument("--output-path", type=Path, default=DATA_DIR / "license_matching_review.csv")
    args = parser.parse_args()
    sbiz = read_csv(args.sbiz_path, {"상가업소번호", "상호명", "지점명", "도로명주소", "지번주소"})
    licenses = read_csv(args.license_path, {"개방자치단체코드", "관리번호", "사업장명", "도로명주소", "지번주소"})
    if len({r["상가업소번호"] for r in sbiz}) != len(sbiz):
        raise ValueError("Duplicate SBIZ IDs; review input.")
    if len({(r["개방자치단체코드"].strip(), r["관리번호"].strip()) for r in licenses}) != len(licenses):
        raise ValueError("Duplicate license IDs; review input.")
    if args.output_path.resolve() in (args.sbiz_path.resolve(), args.license_path.resolve()):
        raise ValueError("Output must not overwrite an input.")

    pairs = compare_sources(sbiz, licenses)
    fields = [
        "sbiz_id", "sbiz_name", "sbiz_branch", "license_id", "license_name",
        "sbiz_road_address", "license_road_address", "sbiz_jibun_address",
        "license_jibun_address", "sbiz_floor", "sbiz_unit", "name_similarity",
        "matching_address_fields", "conflicting_address_fields", "status"
    ]
    args.output_path.parent.mkdir(parents=True, exist_ok=True)
    with args.output_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(pairs)

    counts = Counter(p["status"] for p in pairs)
    print("=== License Matching Diagnostics ===")
    print(f"SBIZ records: {len(sbiz)}")
    print(f"License records: {len(licenses)}")
    print(f"Compared pairs: {len(sbiz) * len(licenses)}")
    for status in ("exact_unique_candidate", "ambiguous_exact", "address_conflict",
                   "same_address_review", "name_only_review"):
        print(f"{status}: {counts[status]}")
    print("No confirmed identity decisions or database updates.")
    print(f"Review CSV: {args.output_path}")


if __name__ == "__main__":
    main()
