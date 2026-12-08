# Historical Development Scripts
English | [한국어](README.ko.md)

This directory preserves experimental and diagnostic scripts developed during the implementation of Tea-Express V2.

These scripts document the process of investigating evidence quality, assessment errors, source traceability, execution recovery, and result finalization.

## Script Overview

| Script | Purpose |
|---|---|
| `check_saved_currentness.py` | Checks evidence recency using previously saved results without changing fit scores. |
| `check_saved_ids.py` | Investigates evidence and source ID resolution, including mocked follow-up tool execution. |
| `check_saved_quality.py` | Re-evaluates the quality of previously collected evidence. |
| `check_saved_quotes.py` | Compares evidence extraction and assessment results for a selected candidate. |
| `finalize_saved_ids.py` | Generates final rankings and visit information from saved assessment results. |
| `fix_final_results.py` | Documents manual corrections to previously generated assessments and recalculates fit scores. |
| `resume_collection.py` | Explores recovery from saved intermediate workflow states. |
| `review_results.py` | Demonstrates manual review decisions and collection-status updates. |

## Execution Notes

These scripts are retained primarily as historical development records.

Several scripts depend on specific timestamped output directories, earlier assessment schemas, or the original package structure. The original execution outputs are not included in the public repository.

Consequently, these scripts are not guaranteed to run directly against the current implementation.

Some scripts invoke Gemini when executed. They should not be treated as offline regression tests.

## Relationship to the Current Implementation

The main workflow and regression tests are maintained separately in the `tea_search_workflow` package.

Selected summaries of historical experiment results are available in the `examples` directory.

Manual assessment corrections and historical experiments are not presented as automated features or independently validated model performance improvements.
