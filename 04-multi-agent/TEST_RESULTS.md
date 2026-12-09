# V4 — Test Results

#### English|[Korean Version](TEST_RESULTS.ko.md)

## 1. Test Environment

- Test date: December 9, 2026
- Operating system: Windows
- Python: 3.14.6
- Google ADK: 2.8.0
- Google GenAI: 2.22.0
- Tavily Python: 0.8.1
- Python dotenv: 1.2.3
- Execution environment: Python virtual environment (.venv)

## 2. Testing Methodology

The V4 architecture was evaluated using offline tests with deterministic fixtures, mock agent runners, and simulated tool calls.

The objectives were to verify:

- Execution and tool-call budgets
- Retry and termination conditions
- Agent execution order
- Input and output validation
- Cross-agent consistency
- Source quotation verification
- Evidence-based recommendation decisions
- Intent analysis and integration
- Personalized scoring

Live API tests were excluded to avoid external API usage and associated costs.

## 3. Initial Test Results

| Test category | Passed | Failed | Not run |
|---|---:|---:|---:|
| Independent module tests | 5 | 0 | 0 |
| Validation and decision tests | 5 | 0 | 0 |
| Orchestrator integration tests | 5 | 6 | 0 |
| Live API tests | 0 | 0 | 5 |
| Total | 15 | 6 | 5 |

Initial offline test file pass rate: **71.4% (15/21)**.

## 4. Failure Analysis

Six integration test files failed during the initial execution:

- `test_orchestrator_search_failfast.py`
- `test_orchestrator_page_budget_integration.py`
- `test_orchestrator_tool_budget_integration.py`
- `test_orchestrator_retry_integration.py`
- `test_orchestrator_reviewer_failfast.py`
- `test_orchestrator_budget_cleanup.py`

### Root Cause

The failures were caused by outdated mock agent runners that did not accommodate the Intent Agent introduced during Phase 3.

The original pipeline began with the Search Agent:

Search → Evaluation → Reviewer

After the introduction of natural language intent analysis, the pipeline became:

Intent → Search → Evaluation → Reviewer

The legacy mock runners raised assertion errors when the newly introduced Intent stage was executed, preventing the tests from reaching their intended validation stages.

Representative error:

```text
AssertionError: Unexpected stage: intent
```

## 5. Corrective Actions

The six affected test files were updated to reflect the current architecture.

The changes included:

- Adding valid mock responses for the Intent Agent.
- Updating expected agent execution sequences where applicable.
- Preserving existing budget, retry, validation, and termination assertions.

No core agent implementation or orchestration logic was changed.

The original test files were preserved in the repository's commit history.

## 6. Final Test Results

| Test file | Initial result | Latest result |
|---|---|---|
| test_orchestrator_budget.py | PASS | PASS |
| test_orchestrator_tool_budget.py | PASS | PASS |
| test_orchestrator_retry.py | PASS | PASS |
| test_intent_analysis.py | PASS | PASS |
| test_personalized_ranking.py | PASS | PASS |
| test_reviewer_validation.py | PASS | PASS |
| test_orchestrator_validation.py | PASS | PASS |
| test_orchestrator_decision.py | PASS | PASS |
| test_orchestrator_source.py | PASS | PASS |
| test_orchestrator_source_decision.py | PASS | PASS |
| test_main_orchestrator.py | PASS | PASS |
| test_orchestrator_budget_integration.py | PASS | PASS |
| test_orchestrator_retry_exhaustion.py | PASS | PASS |
| test_orchestrator_failfast.py | PASS | PASS |
| test_orchestrator_intent.py | PASS | PASS |
| test_orchestrator_search_failfast.py | FAIL | PASS |
| test_orchestrator_page_budget_integration.py | FAIL | PASS |
| test_orchestrator_tool_budget_integration.py | FAIL | PASS |
| test_orchestrator_retry_integration.py | FAIL | PASS |
| test_orchestrator_reviewer_failfast.py | FAIL | PASS |
| test_orchestrator_budget_cleanup.py | FAIL | PASS |

### Summary

| Metric | Before | After |
|---|---:|---:|
| Passed offline test files | 15 | 21 |
| Failed offline test files | 6 | 0 |
| Offline test file pass rate | 71.4% | 100% |
| Live API tests not executed | 5 | 5 |
| Core implementation changes | 0 | 0 |

The final results combine the initial passing tests with the successful re-execution of the six corrected test files. A complete post-correction regression run was not performed.

## 7. Live API Tests — Not Executed

The following tests were excluded from offline execution:

- `test_adk_budget_context.py`
- `test_intent_agent.py`
- `test_search_agent.py`
- `test_evaluation_agent.py`
- `test_reviewer_agent.py`

These tests involve actual LLM or external search API execution.

## 8. Verified Capabilities

The offline tests provide evidence for the following capabilities under the tested conditions:

- Search and page-read budget enforcement
- Agent execution attempt limits
- Retry and retry exhaustion handling
- Budget context restoration
- Sequential multi-agent orchestration
- Intent validation and integration
- Structural validation of intermediate outputs
- Cross-agent candidate identity consistency
- Source quotation matching against collected content
- Reviewer-based decision controls
- Fail-fast behaviour for invalid intermediate results
- Standalone personalized weight and score calculation

## 9. Limitations

The offline test results do not establish:

- Real-world recommendation accuracy
- Live LLM reliability or semantic evaluation accuracy
- External search quality
- Actual ADK tool-budget context propagation during live execution
- Production-level reliability
- API cost reduction
- Performance superiority over other Tea-Express architectures

Personalized scoring remains a standalone component and is not integrated into the main recommendation pipeline.

Mandatory user criteria are not fully integrated into the final recommendation decision.

The 100% offline test file pass rate therefore represents successful execution of the selected offline tests, rather than complete validation of the recommendation system.

## 10. Development Lessons

The initial failures demonstrated the importance of maintaining regression tests when introducing new architectural components.

Adding the Intent Agent changed the pipeline's execution contract, requiring corresponding updates to existing mock runners and execution-order assertions.

This experience highlights the importance of test maintenance, explicit agent contracts, and reproducible validation in multi-agent system development.
