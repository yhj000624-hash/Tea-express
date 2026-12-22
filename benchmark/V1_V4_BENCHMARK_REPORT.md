# Tea-Express V1–V4 Benchmark Report

**English** | [한국어](./V1_V4_BENCHMARK_REPORT.ko.md)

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
| V1 | 5/5 (100%) | 49.963 | 49.963 | 3.0 | 36,333.2 | 4.0 | 0.0 |
| V2 | 2/5 (40%) | 202.334 | 201.427 | 6.2 | 89,232.8 | 9.8 | 0.4 |
| V3 | 5/5 (100%) | 231.267 | 231.267 | 13.8 | 554,792.6 | 3.8 | 3.6 |
| V4 | 2/5 (40%) | 88.030 | 135.566 | 9.6 | 83,898.8 | 5.2 | 1.4 |

The all-run response-time average includes early failures. Therefore, a short average must not be interpreted as successful efficiency without considering execution success. LLM usage events are instrumentation events and are not assumed to equal actual API calls.

## 3. External requirement satisfaction

| Version | Scored recommendations | Supported Pass | Unsupported Pass | Requirement Fail | Cases with ≥1 Supported Pass |
|---|---:|---:|---:|---:|---:|
| V1 | 41 | 20 (48.8%) | 16 (39.0%) | 5 (12.2%) | 5/5 (100%) |
| V2 | 7 | 1 (14.3%) | 5 (71.4%) | 1 (14.3%) | 1/5 (20%) |
| V3 | 11 | 7 (63.6%) | 4 (36.4%) | 0 (0.0%) | 4/5 (80%) |
| V4 | 2 | 2 (100.0%) | 0 (0.0%) | 0 (0.0%) | 2/5 (40%) |

These rates are conditional on recommendations actually produced. Execution failures are reported separately and are not included in the recommendation-level denominator.

## 4. Case-level comparison

| Case | V1 | V2 | V3 | V4 |
|---|---|---|---|---|
| B1 | Success; 8/8 supported | Execution failure | Success; 2/2 supported | Partial; 1/1 supported |
| B2 | Success; 3/6 supported | Success; 0/2 supported | Success; 1/3 supported | Execution failure |
| B3 | Success; 2/10 supported | Success; 1/5 supported | Success; 1/2 supported | Execution failure |
| B4 | Success; 5/12 supported | Execution failure | Success; 0/1 supported | Partial; 1/1 supported |
| B5 | Success; 2/5 supported | Execution failure | Success; 3/3 supported | Execution failure |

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
