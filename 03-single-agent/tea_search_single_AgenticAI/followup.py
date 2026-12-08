import json
from pathlib import Path


def prepare_followup_items(search_result, review_result):
    followup_items = []

    for candidate in search_result["candidates"]:
        for evaluation in candidate["evaluations"]:
            for review in review_result["reviews"]:
                if (
                    candidate["name"] == review["place_name"]
                    and evaluation["criterion"] == review["criterion"]
                    and review["review_status"] in ("fail", "uncertain")
                ):
                    followup_items.append({
                        "place_name": candidate["name"],
                        "original_evaluation": evaluation,
                        "review_status": review["review_status"],
                        "review_reason": review["review_reason"],
                    })

    return followup_items


def main():
    results_dir = Path(__file__).with_name("results")

    with open(results_dir / "raw_recovered.json", encoding="utf-8") as f:
        search_result = json.load(f)

    with open(results_dir / "review_recovered.json", encoding="utf-8") as f:
        review_result = json.load(f)

    followup_items = prepare_followup_items(search_result, review_result)

    output_path = results_dir / "followup_input.json"

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(followup_items, f, ensure_ascii=False, indent=2)

    print(f"[FOLLOWUP ITEMS] {len(followup_items)}")
    print(f"[SAVED] {output_path.name}")


if __name__ == "__main__":
    main()