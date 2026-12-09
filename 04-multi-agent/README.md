# V4 — Multi-Agent Architecture

**English** | [한국어](./README.ko.md) | [Test Results](TEST_RESULTS.md) | [Main Project](../README.md)

## 1. Project Overview

Tea-Express is an AI-powered recommendation system designed to help users discover Korean tea houses, tea-related activities, and cultural experiences based on their individual preferences.

V4 explores a multi-agent architecture that separates intent analysis, information retrieval, evidence-based evaluation, and independent review into specialised agents.

Rather than relying on a single LLM agent to manage the entire recommendation process, this architecture introduces a Python-based Main Orchestrator responsible for controlling agent execution, validating intermediate outputs, enforcing execution budgets, and determining final recommendation statuses.

The primary objective of this version is to explore how explicit agent responsibilities and deterministic execution controls can improve the controllability, traceability, and reliability of an LLM-based recommendation system.

## 2. Development Background

The previous Single-Agent architecture revealed several challenges during development:

- Positive evaluations were sometimes insufficiently supported by collected evidence.
- Reviewer judgments and final recommendation outputs were not always consistent.
- Evidence quotations required additional source verification.
- Repeated search and review operations increased execution complexity and potential API costs.
- Combining multiple responsibilities within a single agent made failure diagnosis difficult.

V4 was developed to investigate an alternative architectural approach based on responsibility separation, explicit agent contracts, and deterministic orchestration.

The architectural transition was motivated by observed reliability issues rather than a demonstrated performance advantage of multi-agent systems.

## 3. Project Scope

The initial proof of concept focuses on tea houses and tea-related experiences in the Insadong area of Seoul, South Korea.

The system is designed to accommodate:

- Natural language requests
- Location preferences
- Tea-related activities
- Preferred atmosphere
- Companion information
- Additional user preferences
- Evidence-based evaluation
- Uncertainty-aware recommendation decisions

Although the architecture supports location information as an input, broader geographical coverage has not been systematically validated.

## 4. Development Roadmap

| Phase | Objective | Implementation status |
|---|---|---|
| Phase 1 | Multi-Agent Architecture | Implemented |
| Phase 2 | Harness Engineering | Implemented and offline-tested |
| Phase 3 | Natural Language Search | Implemented and offline-tested |
| Phase 4 | Personalized Ranking | Partially implemented |

Phase 4 currently provides standalone weight and score calculation functions. Personalized scoring has not yet been integrated into the main recommendation pipeline.

## 5. System Architecture

```mermaid
flowchart TD
    U[User Request] --> O[Main Orchestrator]

    O --> I[Intent Agent]
    I --> IV[Intent Validation]

    IV --> S[Search Agent]
    S --> T[Search and Page Retrieval Tools]
    T --> S
    S --> SV[Search Validation]

    SV --> E[Evaluation Agent]
    E --> EV[Evaluation Validation]
    EV --> Q[Source Quotation Verification]

    Q --> R[Reviewer Agent]
    R --> CV[Cross-Agent Validation]

    CV --> D[Deterministic Recommendation Decision]
    D --> F[Structured JSON Output]

    H[Execution Budget and Retry Control] -.-> I
    H -.-> S
    H -.-> E
    H -.-> R
    H -.-> T

    IV -->|Invalid| X[Structured Error]
    SV -->|Invalid| X
    EV -->|Invalid| X
    CV -->|Invalid| X

    P[Standalone Personalized Scoring]
```

The Main Orchestrator is implemented in Python rather than as an additional LLM agent.

The four specialised LLM agents are executed sequentially. Intermediate results are transferred through structured JSON objects, and each agent invocation uses a separate ADK session.

Personalized scoring is shown separately because it is not currently connected to the main execution pipeline.

## 6. Agent Responsibilities and Contracts

### Main Orchestrator

Responsibilities:

- Control agent execution order.
- Transfer structured intermediate results.
- Validate agent outputs.
- Manage execution budgets and retry conditions.
- Coordinate source quotation verification.
- Stop execution when required validation fails.
- Determine final recommendation statuses.

The Main Orchestrator does not independently generate new recommendation evidence.

### Intent Agent

Responsibilities:

- Convert natural language requests into structured search intent.
- Extract explicitly stated user preferences.
- Preserve uncertainty when information is missing.

Output fields:

- `location`
- `activities`
- `atmosphere`
- `companions`
- `preferences`

The Intent Agent does not perform external searches or generate recommendations.

### Search Agent

Responsibilities:

- Discover potentially relevant tea houses and experiences.
- Collect traceable evidence.
- Retrieve source pages when necessary.
- Preserve candidate names, addresses, quotations, and source URLs.
- Record unresolved questions.

Available tools:

- `search_places`
- `read_page`

The Search Agent is responsible for information collection rather than final evaluation or recommendation.

### Evaluation Agent

Responsibilities:

- Evaluate candidates using eight predefined criteria.
- Assign evaluation statuses and evidence strengths.
- Associate supported claims with evidence quotations and source URLs.
- Preserve uncertainty when sufficient evidence is unavailable.

The Evaluation Agent operates on the collected search results and does not have direct access to external search tools.

### Reviewer Agent

Responsibilities:

- Review the relationship between evaluation claims and supporting evidence.
- Detect unsupported conclusions and inappropriate evidence.
- Assess whether uncertainty has been handled appropriately.
- Return structured review judgments.

Review statuses:

- `pass`
- `fail`
- `uncertain`

The Reviewer Agent does not independently retrieve external information. Its review is based on the information supplied by the preceding stages.

Role separation provides an additional review mechanism, but it does not guarantee statistically independent LLM judgments.

## 7. Natural Language Intent Analysis

The Intent Agent converts natural language into a structured representation that can be passed to the Search Agent.

Illustrative input:

> I would like to find a peaceful tea house in Seoul where I can learn about Korean tea with a friend. English-speaking staff would be helpful.

Illustrative structured output:

```json
{
  "location": "Seoul",
  "activities": ["korean_tea_learning"],
  "atmosphere": ["peaceful"],
  "companions": ["friend"],
  "preferences": ["English-speaking staff"]
}
```

The Main Orchestrator validates the intent structure before allowing the Search Agent to execute.

Both the original user request and the validated search intent are passed to the Search Agent.

This preserves the original context while providing structured information for subsequent retrieval.

The current validation focuses on data structure and field validity rather than semantic accuracy.

## 8. Evaluation Framework

Candidates are evaluated using eight criteria organised into four preference categories.

| Preference category | Evaluation criterion | Criterion ID |
|---|---|---|
| Cultural exploration | Tea and walking experiences | `tea_walk` |
| Cultural exploration | Tea, exhibitions and crafts | `tea_exhibition_craft` |
| Relaxation and socialising | Rest and relaxation | `rest` |
| Relaxation and socialising | Conversation and companionship | `conversation_company` |
| Korean tea culture | Korean tea learning | `korean_tea_learning` |
| Korean tea culture | Korean tea experiences | `korean_tea_experience` |
| Tea expertise | Tea expertise and guidance | `tea_expertise` |
| Tea expertise | Guided tea tasting | `guided_tasting` |

### Evaluation Status

| Status | Meaning |
|---|---|
| `supported` | Sufficient evidence supports the criterion. |
| `unknown` | Available evidence is insufficient to determine suitability. |
| `contradicted` | Sufficient evidence contradicts the criterion. |

### Evidence Strength

| Strength | Meaning |
|---|---|
| `strong` | Direct and substantial supporting or contradicting evidence |
| `moderate` | Meaningful evidence with some limitations |
| `weak` | Limited or indirect evidence |
| `none` | No relevant evidence available |

The system separates evaluation status from evidence strength to avoid treating uncertain information as a confirmed recommendation.

Structural validation checks the presence of all eight criteria, allowed status values, evidence-strength consistency, and required evidence fields.

## 9. Evidence Verification and Review

V4 separates three different forms of verification.

### Structural Validation

Python validation functions check:

- Candidate identities
- Required fields
- Evaluation criteria
- Allowed status values
- Evidence field consistency
- Reviewer output completeness

### Source Quotation Verification

Collected source content is stored during search and page retrieval.

The source verification function checks whether an evaluation quotation appears in the corresponding collected source content.

Possible verification statuses include:

| Status | Meaning |
|---|---|
| `verified` | Quotation matches collected page content. |
| `mismatch` | Collected page content does not contain the quotation. |
| `summary_only` | Quotation matches a search summary without verified page content. |
| `summary_unmatched` | Quotation does not match the collected search summary. |
| `not_checked` | Corresponding source content has not been collected. |
| `no_evidence` | No evidence quotation or source URL was supplied. |

Additional statuses handle missing source URLs or quotations.

The verification mechanism uses exact substring matching against collected content. It does not independently establish semantic relevance, source credibility, or current service availability.

### Reviewer-Based Validation

The Reviewer Agent examines whether the supplied evidence supports the evaluation claim.

For example, evidence indicating that a business sells traditional tea online does not establish that its physical location provides a comfortable environment for relaxation.

This distinction is included in the historical Reviewer challenge fixtures.

## 10. Harness Engineering

V4 introduces deterministic execution controls outside the LLM agents.

### Execution Budgets

| Budget type | Default limit |
|---|---:|
| Search tool calls | 6 per pipeline |
| Page retrieval calls | 6 per pipeline |
| Agent execution attempts | 2 per agent stage |

The budget is managed by Python rather than relying solely on prompt instructions.

Search and page retrieval functions are wrapped with budget-aware decorators. A ContextVar is used to associate tool calls with the active pipeline budget.

### Retry Policy

The retry mechanism handles selected temporary failures:

- `TimeoutError`
- `ConnectionError`

The maximum number of execution attempts is controlled by the execution budget.

Non-retryable errors are not automatically retried.

### Fail-Fast Validation

Invalid intent, search, evaluation, or review results can stop the pipeline before further processing.

Budget exhaustion and retry exhaustion produce structured error outputs.

The current harness controls tool calls and agent execution attempts. It does not implement a complete token, monetary cost, or wall-clock execution budget.

## 11. Recommendation Decision

The final recommendation decision is implemented through deterministic Python logic.

Evaluation statuses are combined with Reviewer judgments and source verification results to produce an `effective_status`.

A supported or contradicted evaluation is retained only when the Reviewer passes the evaluation and the source quotation is verified. Otherwise, its effective status becomes unknown.

Candidate-level recommendation statuses include:

- `eligible`
- `unresolved`
- `excluded`

Pipeline-level statuses include:

- `success`
- `partial`
- `error`

The decision module supports required evaluation criteria. However, the current Main Orchestrator passes an empty required-criteria set.

Consequently, a candidate may be marked eligible even when its evaluation criteria remain unknown, provided that no Reviewer-related blocking issues are present.

The `eligible` status should therefore not be interpreted as a fully verified recommendation.

The current architecture does not automatically initiate additional searches in response to Reviewer failure or uncertainty.

## 12. Personalized Ranking

Phase 4 introduces a standalone personalized scoring module.

The implementation provides:

- `calculate_weights()`
- `calculate_candidate_score()`

Preferred criteria receive a raw weight of 3, while other criteria receive a raw weight of 1.

The weights are normalised so that their sum equals 1.

Only criteria with an effective status of `supported` contribute to the candidate score.

Unknown or contradicted criteria do not increase the score.

This implementation demonstrates a preference-weighted scoring approach. Automatic mapping from user intent to preferred criteria, candidate sorting, and integration with the Main Orchestrator remain future work.

## 13. Testing and Validation

Offline testing was performed using deterministic fixtures, mock agent runners, and simulated tool calls.

### Test Environment

| Component | Version |
|---|---|
| Python | 3.14.6 |
| Google ADK | 2.8.0 |
| Google GenAI | 2.22.0 |
| Tavily Python | 0.8.1 |
| Python dotenv | 1.2.3 |

These versions represent the environment used for the December 2026 verification rather than a confirmed reconstruction of the original development environment.

### Offline Test Results

| Metric | Initial results | Latest results |
|---|---:|---:|
| Passed test files | 15 | 21 |
| Failed test files | 6 | 0 |
| Offline test file pass rate | 71.4% | 100% |
| Live API tests not executed | 5 | 5 |

The six initial failures resulted from legacy mock runners that did not accommodate the Intent Agent introduced during Phase 3.

The affected test files were updated without changing the core agent implementation or orchestration logic.

The latest results combine the original 15 passing test files and the successful re-execution of the six corrected files. A complete post-correction regression run was not performed.

The results demonstrate successful execution of the selected offline tests, not real-world recommendation accuracy.

For detailed results, see [TEST_RESULTS.md](TEST_RESULTS.md).

## 14. Historical Experimental Fixtures

The repository preserves representative evaluation and review fixtures from the development process.

| File | Purpose |
|---|---|
| `test_evaluation_input.json` | Synthetic candidate and source evidence |
| `test_evaluation_output.json` | Stored evaluation output |
| `test_reviewer_challenge_input.json` | Deliberately mismatched evidence and evaluation claim |
| `test_reviewer_challenge_expected.json` | Expected review judgments |
| `test_reviewer_output.json` | Stored Reviewer output |

The Reviewer challenge focuses on whether an unsupported relaxation claim can be identified when the associated evidence refers only to online tea sales.

The stored review output marks this claim as `fail`, while the remaining appropriately uncertain criteria are marked as `pass`.

These fixtures illustrate the intended evidence-review behaviour. They are not a benchmark of real tea-house recommendations or repeated live LLM reliability.

## 15. Project Structure

```text
04-multi-agent/
├── README.md
├── README.ko.md
├── TEST_RESULTS.md
├── TEST_RESULTS.ko.md
├── requirements.txt
└── tea_search_Multi_agenticAI/
    ├── main_orchestrator.py
    ├── intent_agent.py
    ├── intent_analysis.py
    ├── search_agent.py
    ├── search_validation.py
    ├── evaluation_agent.py
    ├── reviewer_agent.py
    ├── reviewer_validation.py
    ├── validation.py
    ├── orchestrator_budget.py
    ├── orchestrator_retry.py
    ├── orchestrator_tool_budget.py
    ├── orchestrator_validation.py
    ├── orchestrator_source.py
    ├── orchestrator_decision.py
    ├── personalized_ranking.py
    ├── tools.py
    ├── reviewer.py
    ├── extract_evaluation_rules.py
    ├── principles/
    │   ├── search.txt
    │   ├── evaluation.txt
    │   ├── evaluation_criteria.txt
    │   ├── reviewer.txt
    │   ├── orchestrator.txt
    │   └── orchestrator_contract.txt
    ├── test_*.py
    └── test_*.json
```

The repository also preserves legacy components and development utilities.

`reviewer.py` is a legacy Reviewer implementation imported by the tools module. It is not the Reviewer Agent used by the main pipeline.

`extract_evaluation_rules.py` is a historical development utility rather than a runtime pipeline component.

The orchestrator principle and contract files document the architectural design but are not dynamically loaded by the current Main Orchestrator.

## 16. Installation and Execution

### Install Dependencies

From the `04-multi-agent` directory:

```bash
python -m pip install -r requirements.txt
```

### Environment Variables

Live execution requires appropriate Gemini and Tavily API credentials.

Example environment variables:

```dotenv
GOOGLE_API_KEY=your_google_api_key
TAVILY_API_KEY=your_tavily_api_key
```

Actual credentials must not be committed to the repository.

The environment variables must be available to the execution process before initiating live agent execution.

### Run Selected Offline Tests

```bash
cd tea_search_Multi_agenticAI

python test_orchestrator_budget.py
python test_orchestrator_tool_budget.py
python test_orchestrator_retry.py
python test_main_orchestrator.py
python test_orchestrator_intent.py
python test_personalized_ranking.py
```

These tests are designed to operate without live API calls.

Avoid automatically discovering and executing all test files, as several historical tests invoke external APIs.

### Pipeline Entry Point

The primary programmatic entry point is:

```python
from main_orchestrator import run_pipeline
```

`run_pipeline()` is an asynchronous function that accepts a natural language user request.

The repository does not currently provide a dedicated command-line interface for the complete multi-agent pipeline.

Live execution requires additional environment configuration and may incur API costs.

## 17. Architectural Trade-offs

| Aspect | Potential benefit | Trade-off |
|---|---|---|
| Specialised agents | Clearer responsibilities | Additional agent interactions |
| Explicit contracts | More structured intermediate outputs | Contract maintenance |
| Deterministic orchestration | Greater execution control | Increased orchestration complexity |
| Independent review stage | Additional evidence checking | Additional LLM calls |
| Execution budgets | Bounded tool and agent attempts | Potentially incomplete evidence |
| Fail-fast validation | Prevents propagation of detected invalid outputs | Early termination |
| Personalized scoring | Preference-sensitive evaluation | Additional integration requirements |

The multi-agent architecture introduces mechanisms intended to improve controllability and failure diagnosis.

However, no controlled experiment has established that V4 outperforms the other Tea-Express architectures in accuracy, latency, reliability, or cost.

## 18. Current Limitations

- The initial proof of concept is geographically limited.
- Live end-to-end recommendation quality has not been systematically evaluated.
- The five live API test files were not executed during the December 2026 verification.
- Actual ADK budget-context propagation during live execution remains unverified.
- Structural validation does not guarantee semantic correctness.
- Exact quotation matching does not establish source credibility or current availability.
- Evaluation evidence is not fully cross-checked against the Search Agent's original evidence records.
- Required user criteria are not fully integrated into final recommendation decisions.
- Personalized scoring is not integrated into the main pipeline.
- The current implementation does not automatically perform targeted re-search after Reviewer failure.
- Agent contracts and some historical implementation details require further alignment.
- Collected source storage is not explicitly isolated or cleared for every pipeline execution.
- No controlled cross-architecture performance comparison has been conducted.

## 19. Future Work

Potential extensions include:

- Integrating personalized scoring into final candidate ranking.
- Mapping structured user intent to required and preferred evaluation criteria.
- Strengthening evidence provenance across agent stages.
- Improving source freshness and current-availability verification.
- Introducing budget-aware targeted re-search.
- Improving pipeline-level error handling and source-state isolation.
- Expanding geographical coverage.
- Adding reproducible live evaluation scenarios.
- Measuring token usage, latency, API costs, and repeated-run consistency.
- Comparing workflow-based, single-agent, hybrid, and multi-agent architectures under controlled conditions.

## 20. Technology Stack

| Category | Technology |
|---|---|
| Programming language | Python |
| Agent framework | Google Agent Development Kit (ADK) |
| LLM integration | Gemini API |
| External search | Tavily API |
| Orchestration | Python, asyncio |
| Execution context | ContextVar |
| Data exchange | JSON |
| Configuration | python-dotenv |
| Testing | Python assertions, mock runners, unittest.mock |
| Version control | Git and GitHub |

## 21. Project Position

V4 represents an exploration of reliability-oriented multi-agent system design within the Tea-Express project.

Its primary contribution is the combination of specialised LLM agents with explicit execution controls, structured validation, source quotation verification, and deterministic recommendation decisions.

The project preserves both successful implementations and observed limitations as part of an iterative architectural investigation.

V4 should be understood as an experimental architecture rather than a production-ready recommendation system or a proven improvement over every previous version.
