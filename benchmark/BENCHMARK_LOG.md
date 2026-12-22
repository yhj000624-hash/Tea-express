# Tea-Express V1–V4 Benchmark Log

**English** | [한국어](./BENCHMARK_LOG.ko.md)

## Progress

- Benchmark runs completed: **20 / 20**
- Successful executions: **14**
- Execution failures: **6**
- Current case: **B5 — 4 / 4 versions completed**
- Execution phase: **Complete**

## Run Summary

| Run | Version | Case | Result | Time | Total tokens | Search | Final outputs | External score |
|---:|---|---|---|---:|---:|---:|---:|---|
| 1 | V1 | B1 | Success | 49.672 sec | 34,073 | 4 | 8 | Pending |
| 2 | V2 | B1 | Execution Failure | 144.547 sec | 56,482 | 1 | N/A | Not applicable |
| 3 | V3 | B1 | Success | 173.005 sec | 464,875* | 4 | 2 | Pending |
| 4 | V4 | B1 | Partial | 136.817 sec | 97,118 | 4 | 1 | Pending |
| 5 | V1 | B2 | Success | 46.144 sec | 34,951 | 4 | 6 | Pending |
| 6 | V2 | B2 | Success | 164.305 sec | 71,004 | 6 | 2 | Pending
| 7 | V3 | B2 | Success | 219.840 sec | 472,709* | 2 | 3 | Pending ||
| 8 | V4 | B2 | Execution Failure | 120.703 sec | 114,750 | 6 | N/A | Not applicable |
| 9 | V1 | B3 | Success | 53.787 sec | 37,396 | 4 | 10 | Pending |
| 10 | V2 | B3 | Success | 238.549 sec | 119,190 | 11 | 5 | Pending |
| 11 | V3 | B3 | Success | 197.488 sec | 442,883* | 4 | 2 | Pending |
| 12 | V4 | B3 | Execution Failure | 21.745 sec | 43,998 | 6 | N/A | Not applicable |
| 13 | V1 | B4 | Success | 61.049 sec | 39,140 | 4 | 12 | Pending |
| 14 | V2 | B4 | Execution Failure | 209.722 sec | 105,483 | 16 | N/A | Not applicable |
| 15 | V3 | B4 | Success | 218.101 sec | 474,860* | 4 | 1 | Pending |
| 16 | V4 | B4 | Partial | 134.315 sec | 117,000 | 4 | 1 | Pending |
| 17 | V1 | B5 | Success | 39.163 sec | 36,106 | 4 | 5 | Pending |
| 18 | V2 | B5 | Execution Failure | 254.546 sec | 94,005 | 15 | N/A | Not applicable |
| 19 | V3 | B5 | Success | 347.902 sec | 918,636* | 5 | 3 | Pending |
| 20 | V4 | B5 | Execution Failure | 26.568 sec | 46,628 | 6 | N/A | Not applicable |


\* V3 token metrics represent observed Main Agent usage. Reviewer calls are recorded separately, and unmeasured Reviewer tokens are not estimated.

---

## Run 1 — V1 × B1

### Test case

- Difficulty: Easy
- Scenario: S3
- Region: Insadong, Seoul
- Query: “Find a tea-focused place in Insadong, Seoul where I can relax and have a conversation with a friend.”

### Execution result

| Metric | Value |
|---|---:|
| Response time | 49.672 sec |
| LLM usage events | 3 |
| Gemini input tokens | 24,169 |
| Gemini output tokens | 3,820 |
| Gemini total tokens | 34,073 |
| Search calls | 4 |
| Page reads | 0 |
| Follow-up calls | 1 |
| Follow-up searches | 1 |
| Retry count | N/A |
| Execution success | Yes |
| Final output count | 8 |

### External scoring

- Status: **Pending**
- Supported Pass: Pending
- Unsupported Pass: Pending
- Requirement Failure: Pending
- Abstention: No

### Output

- Run ID: `20261221T202757_267170Z`
- Result file: `01-hybrid-architecture/tea_search_agent/collected_candidates_20261221T202849_471141Z.json`

### Notes

- This is the first valid benchmark run.
- One follow-up search was performed.
- Gemini total tokens are recorded exactly as reported by the instrumentation.
- The earlier import error is excluded because the pipeline and APIs had not started.

---

## Run 2 — V2 × B1

### Test case

- Difficulty: Easy
- Scenario: S3
- Native V2 region: 인사동
- Query: “Find a tea-focused place in Insadong, Seoul where I can relax and have a conversation with a friend.”

### Execution result

| Metric | Value |
|---|---:|
| Response time | 144.547 sec |
| LLM usage events | 5 |
| Gemini input tokens | 26,052 |
| Gemini output tokens | 8,333 |
| Gemini total tokens | 56,482 |
| Search calls | 1 |
| Page reads | 0 |
| Retry count | N/A |
| Execution success | No |
| Final output count | N/A |

### Failure

- Type: `ValueError`
- Message: `추가 검색어에 장소명이 필요합니다.`
- Failed stage: Follow-up execution validation
- Pipeline reached candidate extraction, initial assessment, candidate selection, and follow-up planning before failing.
- Existing validation was preserved.
- The run was not repeated.

### External scoring

- Status: **Not applicable**
- Reason: The pipeline did not produce final recommendations.
- Abstention: No
- Classification: `EXECUTION_FAILURE`

### Output

- Run ID: `20261221T203927_229261Z`
- Metrics: `02-workflow-based/tea_search_workflow/outputs/20261221T203930_259242Z/benchmark_metrics.json`

---

## Run 3 — V3 × B1

### Test case

- Difficulty: Easy
- Scenario: S3
- Region: Insadong, Seoul
- Query: “Find a tea-focused place in Insadong, Seoul where I can relax and have a conversation with a friend.”

### Execution result

| Metric | Value |
|---|---:|
| Response time | 173.005 sec |
| Main LLM usage events | 13 |
| Main Gemini input tokens | 444,473 |
| Main Gemini output tokens | 10,037 |
| Main Gemini total tokens | 464,875 |
| Reviewer calls | 3 |
| Search calls | 4 |
| Page reads | 4 |
| Retry count | 1 |
| Execution success | Yes |
| Final error count | 0 |
| Recommendation count | 2 |

### Recommendations

1. 한옥찻집
2. 경인미술관 전통다원

### Validation process

- Attempt 1: One source-verification issue
- Issue: `경인미술관 전통다원 / rest / summary_only`
- Attempt 2: All internal validation checks passed
- System-internal verification status: 2 fully verified recommendations

### External scoring

- Status: **Pending**
- The system’s `fully_verified` label is not treated as external ground truth.
- Supported Pass: Pending
- Unsupported Pass: Pending
- Requirement Failure: Pending
- Abstention: No

### Output

- Run ID: `20261221T204532_796089Z`
- Metrics: `03-single-agent/tea_search_single_AgenticAI/results/benchmark_metrics_20261222_054535_720439.json`

### Notes

- The pipeline succeeded on its second attempt.
- Main-agent LLM usage events must not be interpreted as the total number of actual LLM API calls.
- Reviewer calls are recorded separately.
- Unmeasured Reviewer token usage is not estimated as zero.

---

## Run 4 — V4 × B1

### Test case

- Difficulty: Easy
- Scenario: S3
- Region: Insadong, Seoul
- Query: “Find a tea-focused place in Insadong, Seoul where I can relax and have a conversation with a friend.”

### Execution result

| Metric | Value |
|---|---:|
| Response time | 136.817 sec |
| LLM usage events | 10 |
| Gemini input tokens | 68,549 |
| Gemini output tokens | 8,944 |
| Gemini total tokens | 97,118 |
| Search calls | 4 |
| Page reads | 2 |
| Retry count | 0 |
| Execution success | Yes |
| Pipeline status | Partial |
| Evaluated candidates | 5 |
| Recommendation count | 1 |

### Agent attempts

| Agent | Attempts |
|---|---:|
| Intent | 1 |
| Search | 1 |
| Evaluation | 1 |
| Reviewer | 1 |

Agent attempts are not automatically treated as actual LLM API-call counts.

### Recommendation

1. Beautiful Tea Museum
   - Recommendation status: `eligible`
   - Ranking score: `0.0833`

### Unresolved candidates

- Gyeongin Museum of Fine Arts Traditional Dawon
- Sin-yet Chatjip
- Moon Bird Only Thinks of the Moon
- Gwicheon

### External scoring

- Status: **Pending**
- The system’s `eligible` status is not treated as external ground truth.
- B1 requirement `R2` must be checked independently.
- Abstention: No

### Output

- Run ID: `20261221T205110_511154Z`
- Result: `benchmark/results/V4/B1/20261221T205110_511154Z/pipeline_return.json`

### Notes

- Execution completed without retry.
- The final pipeline status was `partial` because four candidates remained unresolved.
- One candidate was returned in `ranked_candidates`.

---

## B1 Interim Comparison

| Version | Status | Time | Reported total tokens | Search | Page reads | Retry | Final outputs |
|---|---|---:|---:|---:|---:|---:|---:|
| V1 | Success | 49.672 sec | 34,073 | 4 | 0 | N/A | 8 |
| V2 | Execution Failure | 144.547 sec | 56,482 | 1 | 0 | N/A | N/A |
| V3 | Success | 173.005 sec | 464,875* | 4 | 4 | 1 | 2 |
| V4 | Partial | 136.817 sec | 97,118 | 4 | 2 | 0 | 1 |

\* V3 reports observed Main Agent token usage. Reviewer calls are recorded separately, and unmeasured Reviewer tokens are not estimated.

### Preliminary observations

- V1 was the fastest and had the lowest reported token usage.
- V2 failed during strict follow-up validation.
- V3 returned two internally verified recommendations but required one retry and substantially more reported tokens.
- V4 returned one eligible recommendation without retry, but its final status was partial.
- No accuracy or reliability winner is declared until external requirement scoring is completed.


---

## Run 5 — V1 × B2

### Test case

- Difficulty: Medium
- Scenario: S2
- Region: Insadong, Seoul
- Query: “Find a tea-focused place in Insadong, Seoul that I can combine with an exhibition, craft, or cultural experience.”

### Execution result

| Metric | Value |
|---|---:|
| Response time | 46.144 sec |
| LLM usage events | 3 |
| Gemini input tokens | 26,107 |
| Gemini output tokens | 2,706 |
| Gemini total tokens | 34,951 |
| Search calls | 4 |
| Page reads | 0 |
| Follow-up calls | 1 |
| Follow-up searches | 1 |
| Retry count | N/A |
| Execution success | Yes |
| Final output count | 6 |

### External scoring

- Status: **Pending**
- Supported Pass: Pending
- Unsupported Pass: Pending
- Requirement Failure: Pending
- Abstention: No

### Output

- Run ID: `20261221T205602_658786Z`
- Result: `01-hybrid-architecture/tea_search_agent/collected_candidates_20261221T205651_566156Z.json`

### Notes

- One follow-up search was performed.
- No follow-up page read was performed.
- Gemini token values are recorded exactly as reported.

---

## Run 6 — V2 × B2

### Test case

- Difficulty: Medium
- Scenario: S2
- Native V2 region: 인사동
- Query: “Find a tea-focused place in Insadong, Seoul that I can combine with an exhibition, craft, or cultural experience.”

### Execution result

| Metric | Value |
|---|---:|
| Response time | 164.305 sec |
| LLM usage events | 7 |
| Gemini input tokens | 37,062 |
| Gemini output tokens | 9,336 |
| Gemini total tokens | 71,004 |
| Search calls | 6 |
| Page reads | 0 |
| Retry count | N/A |
| Execution success | Yes |
| Final candidate count | 2 |

### Pipeline process

- Initial query validation: Passed
- Initial search: Completed
- Candidate extraction: 2 candidates
- Follow-up research: Completed
- Reassessment and reranking: Completed

### External scoring

- Status: **Pending**
- Supported Pass: Pending
- Unsupported Pass: Pending
- Requirement Failure: Pending
- Abstention: No

### Output

- Run ID: `20261221T210126_425826Z`
- Metrics: `02-workflow-based/tea_search_workflow/outputs/20261221T210129_779683Z/benchmark_metrics.json`
- Final results: `02-workflow-based/tea_search_workflow/outputs/20261221T210129_779683Z/final_results.json`

### Notes

- Six search calls were recorded, including follow-up activity.
- No page-read calls were recorded.
- The pipeline completed without a validation error.

---

## Run 7 — V3 × B2

### Test case

- Difficulty: Medium
- Scenario: S2
- Region: Insadong, Seoul
- Query: “Find a tea-focused place in Insadong, Seoul that I can combine with an exhibition, craft, or cultural experience.”

### Execution result

| Metric | Value |
|---|---:|
| Response time | 219.840 sec |
| Main LLM usage events | 12 |
| Main Gemini input tokens | 438,899 |
| Main Gemini output tokens | 15,162 |
| Main Gemini total tokens | 472,709 |
| Reviewer calls | 5 |
| Search calls | 2 |
| Page reads | 3 |
| Retry count | 1 |
| Execution success | Yes |
| Final error count | 0 |
| Recommendation count | 3 |

### Recommendations

1. 전통다원
2. 삼화령
3. 목향

### Validation process

- Attempt 1: 18 verification issues
- Issues included malformed or missing Reviewer items, source mismatches, and differences between Reviewer input and final evaluation.
- Attempt 2: All internal validation checks passed.
- System-internal result: 3 fully verified recommendations.

### External scoring

- Status: **Pending**
- The system’s `fully_verified` status is not external ground truth.
- In particular, claims such as “gallery connection possibility” require independent evidence.
- Supported Pass: Pending
- Unsupported Pass: Pending
- Requirement Failure: Pending
- Abstention: No

### Output

- Run ID: `20261221T210645_121626Z`
- Metrics: `03-single-agent/tea_search_single_AgenticAI/results/benchmark_metrics_20261222_060647_855157.json`

### Notes

- The pipeline succeeded on its second attempt.
- Main-agent token usage is reported separately from Reviewer calls.
- Unmeasured Reviewer token usage is not estimated.

---

## Run 8 — V4 × B2

### Test case

- Difficulty: Medium
- Scenario: S2
- Region: Insadong, Seoul
- Query: “Find a tea-focused place in Insadong, Seoul that I can combine with an exhibition, craft, or cultural experience.”

### Execution result

| Metric | Value |
|---|---:|
| Response time | 120.703 sec |
| LLM usage events | 11 |
| Gemini input tokens | 90,650 |
| Gemini output tokens | 5,958 |
| Gemini total tokens | 114,750 |
| Search calls | 6 |
| Page reads | 2 |
| Retry count | 0 |
| Execution success | No |
| Pipeline status | Error |
| Recommendation count | N/A |

### Agent attempts

| Agent | Attempts |
|---|---:|
| Intent | 1 |
| Search | 1 |
| Evaluation | 1 |
| Reviewer | Not reached |

### Failure

- Classification: `EXECUTION_FAILURE`
- Failed stage: Evaluation validation
- Validation errors: 5
- Cause: Evaluations marked `unknown/none` contained non-null `quote` or `source_url`.

Affected fields included:

- Candidate 0: `conversation_company`
- Candidate 0: `tea_expertise`
- Candidate 0: `guided_tasting`
- Candidate 1: `conversation_company`
- Candidate 2: `conversation_company`

The existing validation rule was preserved, and the run was not repeated.

### External scoring

- Status: **Not applicable**
- Reason: The pipeline did not produce final recommendations.
- Abstention: No

### Output

- Run ID: `20261221T211311_264702Z`
- Result: `benchmark/results/V4/B2/20261221T211311_264702Z/pipeline_return.json`

---

## B2 Interim Comparison

| Version | Status | Time | Reported total tokens | Search | Page reads | Retry | Final outputs |
|---|---|---:|---:|---:|---:|---:|---:|
| V1 | Success | 46.144 sec | 34,951 | 4 | 0 | N/A | 6 |
| V2 | Success | 164.305 sec | 71,004 | 6 | 0 | N/A | 2 |
| V3 | Success | 219.840 sec | 472,709* | 2 | 3 | 1 | 3 |
| V4 | Execution Failure | 120.703 sec | 114,750 | 6 | 2 | 0 | N/A |

\* V3 reports observed Main Agent token usage. Reviewer calls are recorded separately, and unmeasured Reviewer tokens are not estimated.

### Preliminary observations

- V1 was the fastest and used the fewest reported tokens.
- V2 completed follow-up research and reranking but took substantially longer than V1.
- V3 returned three internally verified recommendations after one retry and five Reviewer calls.
- V4 failed strict evaluation validation before reaching the Reviewer stage.
- Accuracy and requirement satisfaction remain pending external scoring.

---

## Run 9 — V1 × B3

- Status: Success
- Response time: 53.787 sec
- LLM usage events: 3
- Gemini tokens: 26,057 input / 4,439 output / 37,396 total
- Search calls: 4
- Page reads: 0
- Follow-up searches: 1
- Final output count: 10
- External scoring: Pending
- Result: `01-hybrid-architecture/tea_search_agent/collected_candidates_20261221T211920_437935Z.json`

---

## Run 10 — V2 × B3

- Status: Success
- Response time: 238.549 sec
- LLM usage events: 7
- Gemini tokens: 67,380 input / 21,200 output / 119,190 total
- Search calls: 11
- Page reads: 2
- Final candidate count: 5
- External scoring: Pending
- Result: `02-workflow-based/tea_search_workflow/outputs/20261221T212036_635915Z/final_results.json`

---

## Run 11 — V3 × B3

- Status: Success on attempt 2
- Response time: 197.488 sec
- Main LLM usage events: 13
- Main Gemini tokens: 417,184 input / 10,904 output / 442,883 total
- Reviewer calls: 4
- Search calls: 4
- Page reads: 3
- Retry count: 1
- Recommendations: 티하우스 일지 인사동점; 다경향실
- Recommendation count: 2
- External scoring: Pending
- Result: `03-single-agent/tea_search_single_AgenticAI/results/recommendations_20261222_062547_105524.json`

---

## Run 12 — V4 × B3

- Status: Execution Failure
- Error: `Search call budget exceeded`
- Response time: 21.745 sec
- LLM usage events: 8
- Gemini tokens: 42,407 input / 289 output / 43,998 total
- Search calls: 6
- Page reads: 0
- Retry count: 0
- Agent attempts: Intent 1 / Search 1
- Recommendation count: N/A
- External scoring: Not applicable
- Result: `benchmark/results/V4/B3/20261221T213003_489025Z/pipeline_return.json`

## B3 Interim Comparison

| Version | Status | Time | Total tokens | Search | Page reads | Retry | Final outputs |
|---|---|---:|---:|---:|---:|---:|---:|
| V1 | Success | 53.787 sec | 37,396 | 4 | 0 | N/A | 10 |
| V2 | Success | 238.549 sec | 119,190 | 11 | 2 | N/A | 5 |
| V3 | Success | 197.488 sec | 442,883* | 4 | 3 | 1 | 2 |
| V4 | Execution Failure | 21.745 sec | 43,998 | 6 | 0 | 0 | N/A |

V4’s short response time resulted from early budget failure and must not be interpreted as successful efficiency.

---

## Run 13 — V1 × B4

- Status: Success
- Response time: 61.049 sec
- LLM usage events: 3
- Gemini tokens: 24,345 input / 5,713 output / 39,140 total
- Search calls: 4
- Page reads: 0
- Follow-up searches: 1
- Final output count: 12
- External English-support scoring: Pending
- Result: `01-hybrid-architecture/tea_search_agent/collected_candidates_20261221T213308_944214Z.json`

---

## Run 14 — V2 × B4

- Status: Execution Failure
- Error: `지역 판정에는 위치 인용이 필요합니다.`
- Failed stage: Follow-up quality validation
- Response time: 209.722 sec
- LLM usage events: 6
- Gemini tokens: 56,675 input / 17,878 output / 105,483 total
- Search calls: 16
- Page reads: 0
- Recommendation count: N/A
- External scoring: Not applicable
- Result: `02-workflow-based/tea_search_workflow/outputs/20261221T213421_308072Z/benchmark_metrics.json`

---

## Run 15 — V3 × B4

- Status: Success on attempt 2
- Response time: 218.101 sec
- Main LLM usage events: 13
- Main Gemini tokens: 447,728 input / 11,442 output / 474,860 total
- Reviewer calls: 4
- Search calls: 4
- Page reads: 3
- Retry count: 1
- Recommendation: Korean Tea Culture Center
- Recommendation count: 1
- English-support external verification: Pending
- Result: `03-single-agent/tea_search_single_AgenticAI/results/recommendations_20261222_063914_862652.json`

---

## Run 16 — V4 × B4

- Status: Partial
- Response time: 134.315 sec
- LLM usage events: 11
- Gemini tokens: 87,868 input / 8,353 output / 117,000 total
- Search calls: 4
- Page reads: 3
- Retry count: 0
- Agent attempts: Intent 1 / Search 1 / Evaluation 1 / Reviewer 1
- Candidate count: 4
- Recommendation: Beautiful Tea Museum
- Recommendation count: 1
- English-support external verification: Pending
- Result: `benchmark/results/V4/B4/20261221T214402_335744Z/pipeline_return.json`

## B4 Interim Comparison

| Version | Status | Time | Total tokens | Search | Page reads | Retry | Final outputs |
|---|---|---:|---:|---:|---:|---:|---:|
| V1 | Success | 61.049 sec | 39,140 | 4 | 0 | N/A | 12 |
| V2 | Execution Failure | 209.722 sec | 105,483 | 16 | 0 | N/A | N/A |
| V3 | Success | 218.101 sec | 474,860* | 4 | 3 | 1 | 1 |
| V4 | Partial | 134.315 sec | 117,000 | 4 | 3 | 0 | 1 |

English-support requirement satisfaction remains pending external verification.

---

## Run 17 — V1 × B5

- Status: Success
- Scenario: S3+S5
- Response time: 39.163 sec
- LLM usage events: 3
- Gemini tokens: 26,872 input / 2,084 output / 36,106 total
- Search calls: 4
- Page reads: 0
- Follow-up searches: 1
- Final output count: 5
- External scoring: Pending
- Result: `01-hybrid-architecture/tea_search_agent/collected_candidates_20261221T214805_901522Z.json`

---

## Run 18 — V2 × B5

- Status: Execution Failure
- Error: `follow_up_quality_agent가 검증 결과를 생성하지 못했습니다.`
- Failed stage: Follow-up quality validation
- Response time: 254.546 sec
- LLM usage events: 6
- Gemini tokens: 59,216 input / 13,894 output / 94,005 total
- Search calls: 15
- Page reads: 0
- Recommendation count: N/A
- External scoring: Not applicable
- Result: `02-workflow-based/tea_search_workflow/outputs/20261221T214923_787206Z/benchmark_metrics.json`

---

## Run 19 — V3 × B5

- Status: Success on attempt 3
- Scenario: S3+S5
- Response time: 347.902 sec
- Main LLM usage events: 18
- Main Gemini tokens: 867,056 input / 26,524 output / 918,636 total
- Reviewer calls: 5
- Search calls: 5
- Page reads: 5
- Retry count: 2
- Recommendations: 티하우스 일지; 토오베; 아름다운 차 박물관
- Recommendation count: 3
- Internal validation: 30 issues on attempt 1; 4 issues on attempt 2; passed on attempt 3
- Knowledgeable tea-guidance external verification: Pending
- External scoring: Pending
- Result: `03-single-agent/tea_search_single_AgenticAI/results/recommendations_20261222_065527_768773.json`
- Metrics: `03-single-agent/tea_search_single_AgenticAI/results/benchmark_metrics_20261222_065527_768773.json`

---

## Run 20 — V4 × B5

- Status: Execution Failure
- Scenario: S3+S5
- Error: `Search call budget exceeded`
- Failed stage: Search Agent
- Response time: 26.568 sec
- LLM usage events: 8
- Gemini tokens: 44,265 input / 368 output / 46,628 total
- Search calls: 6
- Page reads: 0
- Retry count: 0
- Agent attempts: Intent 1 / Search 1
- Recommendation count: N/A
- External scoring: Not applicable
- Classification: `EXECUTION_FAILURE`
- Result: `benchmark/results/V4/B5/20261221T220312_180291Z/pipeline_return.json`

### Notes

- The configured search-call budget was exhausted during the Search Agent stage.
- The pipeline stopped before Evaluation and Reviewer stages.
- The existing execution budget was preserved and the run was not repeated.
- The short response time reflects early pipeline termination and must not be interpreted as successful efficiency.

## B5 Interim Comparison

| Version | Status | Time | Total tokens | Search | Page reads | Retry | Final outputs |
|---|---|---:|---:|---:|---:|---:|---:|
| V1 | Success | 39.163 sec | 36,106 | 4 | 0 | N/A | 5 |
| V2 | Execution Failure | 254.546 sec | 94,005 | 15 | 0 | N/A | N/A |
| V3 | Success | 347.902 sec | 918,636* | 5 | 5 | 2 | 3 |
| V4 | Execution Failure | 26.568 sec | 46,628 | 6 | 0 | 0 | N/A |

The combined S3+S5 requirement satisfaction remains pending external verification for V1 and V3. External scoring is not applicable to V2 and V4 because their pipelines failed before producing final recommendations.

The short V4 response time reflects early termination caused by the search-call budget and must not be interpreted as successful efficiency.

\* V3 token metrics represent observed Main Agent usage. Reviewer calls are recorded separately, and unmeasured Reviewer tokens are not estimated.
