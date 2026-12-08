# Tea-Express V3

## Single-Agent Architecture with Evidence Verification and Reviewer-Based Guardrails

English|[한국어 README](./README.ko.md)

## Project Overview

Tea-Express is an AI-powered recommendation system designed to help users discover tea houses, tea-related activities, and cultural experiences in South Korea based on their preferences.

Unlike the workflow-based architecture in V2, V3 introduces an agentic approach in which a central LLM-based agent autonomously selects tools, collects evidence, evaluates candidates, and generates recommendations.

The primary objective of V3 is to improve the reliability of agent-generated recommendations while maintaining autonomous decision-making.

## Development Motivation

During the development process, several challenges were identified:

- Evaluations generated without sufficient supporting evidence.
- Inconsistencies between search summaries and original webpage content.
- Discrepancies between reviewer-approved evaluations and final agent outputs.
- Recommendations generated despite insufficient evidence for essential user requirements.
- Increased execution costs caused by repeated tool calls and correction attempts.

To address these challenges, V3 incorporates evidence verification, reviewer-based validation, bounded retries, and evidence-based abstention.

## System Architecture

```mermaid
flowchart TD
    A[User Request] --> B[Main Agent]
    P[Evaluation Principles] --> B
    B --> C[Search Tool]
    B --> D[Page Extraction Tool]
    C --> E[Tavily API]
    D --> E
    C --> F[Collected Evidence]
    D --> F
    F --> B
    B --> G[LLM-based Reviewer]
    G --> B
    B --> H[Structured Output]
    H --> I[Python Validation]
    F --> I
    I --> J{Validation Errors?}
    J -->|Retry Available| B
    J -->|No Errors or Retry Limit Reached| K[Verification-based Classification]
    K --> L[Recommendation Output]
    K --> M[Execution Logs]
```

V3 consists of a single main agent supported by an auxiliary LLM-based reviewer and Python-based validation mechanisms. It is therefore more precisely described as a single main agent with reviewer-based guardrails rather than a strictly isolated single-agent system.

## Core Features

### 1. Autonomous Tool Selection

The main agent determines which tools to use during execution.

- `search_places`: Searches for relevant locations using the Tavily API.
- `read_page`: Extracts webpage content for evidence collection.
- `review_evidence`: Requests an additional review of candidate evaluations.

### 2. Principle-Based Evaluation

Evaluation principles are maintained separately in `Principle.txt`.

| Scenario | Evaluation Criteria |
|---|---|
| S2 — Tea Walk and Cultural Activities | `tea_walk`, `tea_exhibition_craft` |
| S3 — Rest and Conversation | `rest`, `conversation_company` |
| S4 — Korean Tea Learning and Experience | `korean_tea_learning`, `korean_tea_experience` |
| S5 — Tea Expertise and Guided Tasting | `tea_expertise`, `guided_tasting` |

Each evaluation includes a status, evidence strength, reasoning, supporting quotation, and source URL.

English-language support is evaluated separately and treated as an essential requirement for S4 or when explicitly requested.

### 3. Evidence Verification

Supporting quotations are checked against collected webpage content and search summaries.

| Verification Status | Description |
|---|---|
| `verified` | Quotation matches collected webpage content. |
| `summary_only` | Quotation is supported only by a search summary. |
| `summary_unmatched` | Quotation cannot be matched to the search summary. |
| `mismatch` | Quotation does not match collected webpage content. |
| `not_checked` | Independent verification has not been completed. |

Quotation matching does not guarantee factual accuracy or current availability.

### 4. Reviewer-Based Validation

An auxiliary LLM-based reviewer examines the logical consistency of candidate evaluations.

The system tracks whether the final evaluation matches the evaluation previously submitted to the reviewer. Modified evaluations require additional review.

### 5. Bounded Retry Mechanism

When validation errors are detected, the main agent receives feedback and attempts to correct its output.

The representative historical executions allowed a maximum of three total attempts, including the initial attempt.

Unresolved errors are retained and reflected in the final verification status.

### 6. Verification-Based Classification

Recommendation results are classified into four groups:

- `fully_verified`
- `structurally_valid_only`
- `unverified`
- `invalid`

Full verification indicates that the implemented validation requirements have been satisfied. It does not guarantee factual correctness or satisfaction of every user preference.

### 7. Evidence-Based Abstention

When essential user requirements cannot be sufficiently supported by available evidence, the agent can return `no_match` instead of forcing a recommendation.

## Experimental Results

Three representative historical executions conducted on October 11, 2026, were selected for analysis.

All three executions focused on the Insadong area of Seoul.

| Metric | S2 | S3 | S4 |
|---|---:|---:|---:|
| Total attempts | 3 | 2 | 3 |
| Initial validation errors | 2 | 5 | 6 |
| Final validation errors | 1 | 0 | 0 |
| Fully verified recommendations | 1 | 0 | 0 |
| Structurally valid-only recommendations | 1 | 0 | 0 |
| Recommendation status | Recommended | No match | No match |

### S2 — Partial Verification

Execution ID: `20261011_095038_389342`

Validation errors: **2 → 1 → 1**

The reviewer consistency error was resolved, but a source verification mismatch remained after the final attempt.

The system classified Beautiful Tea Museum as `fully_verified` and Kyung-in Museum Traditional Tea House as `structurally_valid_only`.

### S3 — Reviewer Consistency and Abstention

Execution ID: `20261011_093609_040391`

Validation errors: **5 → 0**

All recorded reviewer consistency errors were resolved during the second attempt.

However, the agent returned `no_match` because sufficient evidence for comfortable rest and suitability for conversation was unavailable.

### S4 — Evidence Verification and English Support

Execution ID: `20261011_090931_618368`

Validation errors: **6 → 1 → 0**

All recorded validation errors were resolved by the third attempt.

However, the agent returned `no_match` because English-language guidance for Korean tea experiences could not be sufficiently verified.

### Observed Error Reduction

- Initial validation errors: 13
- Final validation errors: 1
- Observed validation error reduction: 92.3%
- Executions with no remaining validation errors: 2 out of 3

These figures describe three selected historical executions, not overall recommendation accuracy or general system reliability. Errors may also be resolved by changing unsupported evaluations to `unknown`.

Selected execution records are available in the [examples directory](./examples).

## Technology Stack

- Python
- Google Agent Development Kit (ADK)
- Google Gemini API
- Tavily API
- Python-based validation
- JSON
- python-dotenv

## Project Structure

```text
03-single-agent/
├── agent.py
├── tools.py
├── reviewer.py
├── validation.py
├── run.py
├── Principle.txt
├── followup.py
├── ranking.py
├── recheck_offline.py
├── test_*.py
├── examples/
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── README_KR.md
```

| File | Responsibility |
|---|---|
| `agent.py` | Main agent configuration |
| `tools.py` | Search, extraction, and evidence verification |
| `reviewer.py` | LLM-based evaluation review |
| `validation.py` | Structured output validation |
| `run.py` | Execution, retries, and result processing |
| `Principle.txt` | Evaluation principles |
| `followup.py` | Supporting follow-up logic |
| `ranking.py` | Supporting ranking logic |
| `recheck_offline.py` | Offline rechecking of saved results |
| `test_*.py` | Testing and validation scripts |
| `examples/` | Selected historical execution records |

## Installation and Execution

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file using `.env.example` as a reference:

```env
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=your_google_api_key
TAVILY_API_KEY=your_tavily_api_key
```

Select a predefined scenario in `run.py` and execute:

```bash
python run.py
```

Live execution requires valid API credentials and may incur API usage costs.

## Testing

The following offline checks passed during the December 2026 reconstruction:

```bash
python -m py_compile tools.py
python test_source_verification.py
python test_review_tracker.py
python test_integration.py
```

These checks cover source verification, reviewer consistency tracking, failed review handling, and integration between validation components.

Some additional tests require original execution records or live API access.

## Version Recovery and Limitations

This version was reconstructed in December 2026 using files and execution records retained from the October 2026 single-agent development stage.

Multi-agent-specific tool-budget dependencies were removed from the reconstructed `tools.py`.

Current limitations include:

- Exact equivalence to the original October source-code snapshot has not been established.
- No new end-to-end live API execution has been performed after reconstruction.
- Historical experiments were limited to Insadong, Seoul.
- S5 has not been validated through a completed live experiment.
- Some later evaluation principle adjustments have not been retested through live execution.
- Strict evidence requirements may exclude potentially suitable locations.
- The raw agent recommendation summary may include candidates that do not pass full verification.
- Bounded retries do not constitute comprehensive tool-call budget management.
- Original collected webpage contents and full execution logs are excluded from the public repository.

## Transition to V4

V3 combines autonomous agent execution with evidence verification and controlled correction mechanisms.

However, concentrating search, evaluation, and recommendation responsibilities within one main agent creates challenges in execution control, responsibility separation, and maintainability.

These challenges motivate the development of V4:

- Specialized agents with defined responsibilities
- Centralized orchestration
- Agent-specific principles and contracts
- Search budget management
- Validation and termination conditions
- Natural-language intent analysis
- Personalized recommendation ranking

## Project Evolution

| Version | Architecture | Primary Focus |
|---|---|---|
| V1 | Hybrid Workflow and Agentic AI | Initial recommendation system |
| V2 | Workflow Architecture | Structured execution |
| V3 | Single-Agent Architecture with Guardrails | Agent autonomy and reliability |
| V4 | Multi-Agent Architecture | Orchestration and personalization |
