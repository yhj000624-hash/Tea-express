import argparse
import asyncio
import json
import sys
import time
import traceback
import importlib
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "benchmark" / "benchmark_cases.json"
RESULTS_DIR = ROOT / "benchmark" / "results"


VERSION_DIRS = {
    "V1": ROOT / "01-hybrid-architecture",
    "V2": ROOT / "02-workflow-based",
    "V3": ROOT / "03-single-agent",
    "V4": ROOT / "04-multi-agent",
}


def load_case(case_id: str) -> dict:
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))

    for case in data["test_cases"]:
        if case["id"] == case_id:
            return case

    raise ValueError(f"Unknown benchmark case: {case_id}")


def snapshot_files(version_dir: Path) -> set[str]:
    return {
        str(path.relative_to(ROOT))
        for path in version_dir.rglob("*")
        if (
            path.is_file()
            and "__pycache__" not in path.parts
            and path.suffix != ".pyc"
        )
    }


async def run_version(version: str, case: dict):
    query = case["query"]
    scenario = case["scenario"]

    if version == "V1":
        package_parent = ROOT / "01-hybrid-architecture"
        sys.path.insert(0, str(package_parent))

        module = importlib.import_module(
            "tea_search_agent.run_collection"
        )

        return await module.main(query)

    if version == "V2":
        package_parent = ROOT / "02-workflow-based"
        sys.path.insert(0, str(package_parent))

        module = importlib.import_module("tea_search_workflow.run_collection")

        target_segments = scenario.split("+")

        native_regions = {
            "Insadong, Seoul": "인사동",
        }

        native_region = native_regions.get(case["region"])

        if native_region is None:
            raise ValueError(
                f"No V2 native region mapping: {case['region']}"
            )

        return await module.main(
            region=native_region,
            user_request=query,
            target_segments=target_segments,
        )

    if version == "V3":
        module_dir = (
            ROOT
            / "03-single-agent"
            / "tea_search_single_AgenticAI"
        )
        sys.path.insert(0, str(module_dir))

        module = importlib.import_module("run")

        return await module.main(
            scenario=scenario,
            user_request=query,
        )

    if version == "V4":
        module_dir = (
            ROOT
            / "04-multi-agent"
            / "tea_search_Multi_agenticAI"
        )
        sys.path.insert(0, str(module_dir))

        module = importlib.import_module("main_orchestrator")

        return await module.run_pipeline(query)
    raise ValueError(f"Unknown version: {version}")


async def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--version",
        required=True,
        choices=["V1", "V2", "V3", "V4"],
    )
    parser.add_argument(
        "--case",
        required=True,
        choices=["B1", "B2", "B3", "B4", "B5"],
    )

    args = parser.parse_args()
    case = load_case(args.case)

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S_%fZ"
    )

    output_dir = RESULTS_DIR / args.version / args.case / run_id
    output_dir.mkdir(parents=True, exist_ok=False)

    version_dir = VERSION_DIRS[args.version]
    files_before = snapshot_files(version_dir)

    started = time.perf_counter()
    result = None
    error = None

    try:
        result = await run_version(args.version, case)
        adapter_completed = True

    except Exception as exc:
        adapter_completed = False
        error = {
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }

    elapsed = time.perf_counter() - started
    files_after = snapshot_files(version_dir)
    generated_files = sorted(files_after - files_before)

    manifest = {
        "run_id": run_id,
        "version": args.version,
        "case_id": args.case,
        "difficulty": case["difficulty"],
        "scenario": case["scenario"],
        "region": case["region"],
        "query": case["query"],
        "adapter_completed": adapter_completed,
        "adapter_elapsed_sec": round(elapsed, 3),
        "generated_files": generated_files,
        "error": error,
    }

    (output_dir / "run_manifest.json").write_text(
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    if result is not None:
        (output_dir / "pipeline_return.json").write_text(
            json.dumps(
                result,
                ensure_ascii=False,
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )

    print(
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
        )
    )

    if not adapter_completed:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())