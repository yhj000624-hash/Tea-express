# Historical Experiment Results
English | [한국어](README.ko.md)

This directory contains selected results from the development of Tea-Express V2 in September 2026.

The examples illustrate how evidence validation, assessment, uncertainty handling, and offline finalization were investigated during development.

## Experiments

| File | Purpose | Observed Results |
|---|---|---|
| `01_evidence_id_validation.json` | Evidence ID resolution and mocked tool execution | 5 candidates, 12 mocked tool calls, 0 real Tavily calls |
| `02_quote_extraction_comparison.json` | Comparison of evidence extraction approaches | Extracted quotes increased from 1 to 6, while supported criteria increased from 0 to 3 for one candidate |
| `03_offline_finalization.json` | Ranking and finalization using saved assessments | 5 candidates processed without additional API calls during finalization |

## Data Preparation

These files are condensed summaries of historical experiment outputs rather than unmodified execution logs.

Third-party quotations, unnecessary source URLs, and detailed raw search results have been omitted. The original candidate IDs, assessment counts, and recorded experiment outcomes have been retained.

## Interpretation and Limitations

- These examples document development experiments, not controlled benchmark results.
- An increase in supported assessments does not necessarily indicate improved assessment accuracy.
- Zero Tavily calls does not imply zero LLM usage or zero total experiment cost.
- Historical results may use earlier versions of the assessment schema.
- The current availability of the recommended activities and opening hours has not been independently verified.
- These examples should not be treated as current travel recommendations.

The current implementation was separately checked using nine regression test modules in December 2026.
