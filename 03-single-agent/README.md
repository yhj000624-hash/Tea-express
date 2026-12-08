# V3 — Single-Agent Architecture
## Single-Agent Architecture with Evidence Verification and Reviewer-Based Guardrails

**English** | [한국어](./README.ko.md)

## 1. Project Overview

Tea-Express is an AI-powered recommendation system designed to help users discover tea houses, tea-related activities, and cultural experiences in South Korea based on their preferences.

V3 explores an agentic approach in which a central LLM-based agent autonomously selects search and page extraction tools, evaluates candidate locations, and generates recommendations based on collected evidence.

Unlike the workflow-based architecture in V2, V3 allows the main agent to make decisions during execution rather than relying entirely on a predefined sequence of operations.

The primary focus of this version is improving the reliability of agent-generated recommendations through evidence verification, reviewer-based validation, bounded retries, and evidence-based abstention.

## 2. Development Motivation

During the development of earlier versions, several challenges were identified:

- Evaluations were not always supported by sufficient evidence.
- Search summaries could contain information that was not independently confirmed in the original webpage.
- Final evaluations could differ from evaluations previously reviewed by the reviewer.
- Recommendations could be generated despite insufficient evidence for essential user requirements.
- Repeated tool calls and correction attempts could increase execution costs.

V3 was developed to investigate how an agentic recommendation system could address these issues while maintaining flexibility in its decision-making process.

## 3. System Architecture

V3 consists of a single main agent supported by an LLM-based reviewer and Python-based validation mechanisms.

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

    B --> H[Structured Agent Output]
    H --> I[Python Validation]
    F --> I

    I --> J{Validation Errors?}
    J -->|Yes - Retry Available| B
    J -->|No or Retry Limit Reached| K[Verification-based Classification]

    K --> L[Recommendation Output]
    K --> M[Execution Logs]
```

The main agent is responsible for search decisions, candidate evaluation, and recommendation generation. The reviewer provides an additional evaluation consistency check, while Python-based validation independently checks the structure, evidence references, and review consistency of the generated output.

Although this version is referred to as a single-agent architecture, it includes an auxiliary LLM-based reviewer. It is therefore more precisely described as a single main agent with reviewer-based guardrails rather than a strictly isolated single-agent system.

## 4. Core Features

### 4.1 Autonomous Tool Selection

The main agent determines which tools to use during execution.

Available tools include:

- `search_places`: Searches for relevant tea houses and tea-related experiences using the Tavily API.
- `read_page`: Extracts webpage content for further investigation.
- `review_evidence`: Requests an additional review of candidate evaluations.

This approach allows the agent to adapt its investigation based on the information collected during execution.

### 4.2 Principle-Based Evaluation

Evaluation principles are defined separately in `Principle.txt`.

Each candidate is evaluated using eight criteria:

| Scenario | Evaluation Criteria |
|---|---|
| S2 — Tea Walk and Cultural Activities | `tea_walk`, `tea_exhibition_craft` |
| S3 — Rest and Conversation | `rest`, `conversation_company` |
| S4 — Korean Tea Learning and Experience | `korean_tea_learning`, `korean_tea_experience` |
| S5 — Tea Expertise and Guided Tasting | `tea_expertise`, `guided_tasting` |

Each evaluation contains:

- Criterion
- Evaluation status
- Evidence strength
- Reasoning
- Supporting quotation
- Source URL

Evaluation status is classified as `supported`, `contradicted`, or `unknown`.

Evidence strength is classified as `strong`, `moderate`, `weak`, or `none`.

English-language support is evaluated separately and is treated as an essential requirement for S4, or when explicitly requested in other scenarios.

### 4.3 Evidence Verification

The system checks whether supporting quotations can be located in the collected webpage content or search summaries.

Representative verification statuses include:

| Status | Description |
|---|---|
| `verified` | The quotation matches collected webpage content. |
| `summary_only` | The quotation is supported only by a search summary. |
| `summary_unmatched` | The quotation cannot be matched to the available search summary. |
| `mismatch` | The quotation does not match the collected webpage content. |
| `not_checked` | Independent verification has not been completed. |

Search summaries are not automatically treated as equivalent to original webpage evidence.

This mechanism helps identify unsupported or inconsistent evidence. However, quotation matching alone does not establish factual truth or guarantee that the information remains current.

### 4.4 Reviewer-Based Validation

An auxiliary LLM-based reviewer examines the logical consistency of candidate evaluations.

The system also tracks whether the final evaluation matches the evaluation submitted to the reviewer.

If relevant evaluation fields are modified after review, the previous review is no longer sufficient to validate the modified evaluation.

This mechanism addresses inconsistencies between reviewed evaluations and final agent outputs.

The reviewer does not independently guarantee the factual accuracy of source information.

### 4.5 Bounded Retry Mechanism

When validation errors are detected, the main agent receives feedback and is given an opportunity to correct its output.

The retry mechanism is bounded to prevent unlimited correction attempts and unnecessary execution costs.

The representative historical runs used a maximum of three total attempts, including the initial attempt.

If errors remain after the retry limit is reached, the affected results retain their corresponding verification status rather than automatically being classified as fully verified.

### 4.6 Verification-Based Recommendation Classification

Recommendation results are separated into four groups:

- `fully_verified`
- `structurally_valid_only`
- `unverified`
- `invalid`

This classification distinguishes results that satisfy the implemented verification requirements from results that have unresolved verification or structural issues.

A fully verified result indicates that the implemented checks have been satisfied. It does not necessarily mean that every user preference has been satisfied or that the underlying information is objectively correct.

### 4.7 Evidence-Based Abstention

The system supports two recommendation summary statuses:

- `recommended`
- `no_match`

When essential user requirements cannot be sufficiently supported by available evidence, the agent can return `no_match` instead of forcing a recommendation.

This separates technical validation from recommendation suitability.

## 5. Experimental Results

Three representative historical executions from October 11, 2026, were selected to demonstrate different aspects of the architecture.

All three executions focused on the Insadong area of Seoul.

| Metric | S2 | S3 | S4 |
|---|---:|---:|---:|
| Total attempts | 3 | 2 | 3 |
| Initial validation errors | 2 | 5 | 6 |
| Final validation errors | 1 | 0 | 0 |
| Fully verified recommendations | 1 | 0 | 0 |
| Structurally valid-only recommendations | 1 | 0 | 0 |
| Agent recommendation status | Recommended | No match | No match |

### Case 1: Partial Verification and Recommendation Classification — S2

Execution ID: `20261011_095038_389342`

Validation errors across attempts:

```text
Attempt 1: 2 errors
Attempt 2: 1 error
Attempt 3: 1 error
```

The reviewer consistency error was resolved through retrying. However, a source verification mismatch remained after the final attempt.

The original agent recommended two locations:

- Beautiful Tea Museum (아름다운차박물관)
- Kyung-in Museum Traditional Tea House (경인미술관 전통다원)

The validation mechanism separated these recommendations into `fully_verified` and `structurally_valid_only` groups.

This case demonstrates both the usefulness and limitations of bounded retries and verification-based classification.

### Case 2: Reviewer Consistency and Abstention — S3

Execution ID: `20261011_093609_040391`

Validation errors across attempts:

```text
Attempt 1: 5 errors
Attempt 2: 0 errors
```

Five inconsistencies between reviewed evaluations and final evaluations were detected during the initial attempt.

All recorded validation errors were resolved during the second attempt.

However, the agent returned `no_match` because sufficient evidence was not available to establish two essential requirements:

- Comfortable rest
- Suitability for conversation with companions

This case demonstrates that successful validation does not necessarily result in a recommendation.

### Case 3: Evidence Verification and English-Language Requirements — S4

Execution ID: `20261011_090931_618368`

Validation errors across attempts:

```text
Attempt 1: 6 errors
Attempt 2: 1 error
Attempt 3: 0 errors
```

The system detected evidence supported only by search summaries and quotations that did not match collected webpage content.

All recorded validation errors were resolved by the third attempt.

Nevertheless, the agent returned `no_match` because English-language guidance for Korean tea experiences could not be sufficiently verified.

### Observed Validation Error Reduction

Across the three selected executions:

- Initial validation errors: 13
- Final validation errors: 1
- Observed reduction: 92.3%
- Executions with no remaining validation errors: 2 out of 3

These figures describe the reduction in recorded validation errors across three selected historical executions. They should not be interpreted as recommendation accuracy, factual accuracy, or general system reliability.

Errors may also be resolved by changing unsupported evaluations to `unknown`, rather than obtaining stronger evidence.

## 6. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Agent Framework | Google Agent Development Kit (ADK) |
| Large Language Model | Google Gemini |
| Web Search and Page Extraction | Tavily API |
| Validation | Python-based validation |
| Configuration | Environment variables and python-dotenv |
| Output and Execution Logging | JSON |

## 7. Project Structure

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
├── test_integration.py
├── test_recommendation_summary.py
├── test_reviewer.py
├── test_review_tracker.py
├── test_saved_results.py
├── test_source_verification.py
├── test_tools.py
├── test_validation.py
├── test_verification.py
├── examples/
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── README_KR.md
```

### Main Components

| File | Responsibility |
|---|---|
| `agent.py` | Main agent configuration and tool registration |
| `tools.py` | Search, page extraction, evidence collection, and verification |
| `reviewer.py` | LLM-based evaluation review |
| `validation.py` | Structured output and recommendation validation |
| `run.py` | Agent execution, validation, retries, and result processing |
| `Principle.txt` | Evaluation principles and recommendation requirements |
| `ranking.py` | Supporting ranking logic |
| `followup.py` | Supporting follow-up processing |
| `recheck_offline.py` | Offline rechecking of saved results |
| `examples/` | Selected historical execution results |

## 8. Installation and Execution

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Configure Environment Variables

Create a `.env` file using `.env.example` as a reference.

```env
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=your_google_api_key
TAVILY_API_KEY=your_tavily_api_key
```

API keys are not included in the repository.

### Run the Agent

Select the desired predefined scenario in `run.py`, then execute:

```bash
python run.py
```

Live execution requires valid API credentials and may incur API usage costs.

## 9. Testing and Validation

The following checks were successfully performed during the December 2026 reconstruction:

```bash
python -m py_compile tools.py
python test_source_verification.py
python test_review_tracker.py
python test_integration.py
```

These checks cover:

- Source quotation verification
- Reviewer consistency tracking
- Detection of modified or unreviewed evaluations
- Handling of failed review attempts
- Prevention of invalid results from passing full verification
- Integration between validation components

Additional test scripts are retained in the repository.

Some saved-result tests depend on original execution logs that are not included in the public repository. Tests involving live API calls may incur costs.

## 10. Version Recovery and Reproducibility

This version was reconstructed in December 2026 using files and execution records retained from the single-agent development stage in October 2026.

Multi-agent-specific tool-budget dependencies introduced during later development were removed from the reconstructed `tools.py`.

The reconstructed version passed the offline checks listed above.

However:

- Exact equivalence to the original October source-code snapshot has not been established.
- The historical experimental results were generated before reconstruction.
- A new end-to-end live API execution has not been performed after reconstruction.
- Original collected webpage contents are excluded from the public repository.

The selected historical execution records are available in `examples/`.

## 11. Limitations

- Historical experiments were limited to the Insadong area of Seoul.
- Only a small number of representative executions are presented.
- S5 was defined but was not validated through a completed live experiment.
- Some later evaluation principle adjustments were not retested through live execution.
- Strict evidence requirements may exclude potentially suitable locations.
- Quotation matching does not guarantee semantic correctness or factual accuracy.
- The raw agent recommendation summary may still include candidates that do not pass full verification.
- Bounded retries reduce the risk of unlimited correction attempts but do not constitute a complete tool-call budget management system.
- Personalized ranking and broader natural-language intent interpretation require further development.

## 12. Transition to V4

V3 demonstrates how a central agent can be supported by evidence verification, reviewer-based validation, and controlled correction mechanisms.

However, combining search decisions, evaluation, and recommendation generation within one main agent creates challenges in responsibility separation, execution control, and maintainability.

These limitations motivate the transition to V4, which explores:

- Specialized agents with clearly defined responsibilities
- Centralized orchestration
- Agent-specific principles and contracts
- Search budget management
- Validation and termination conditions
- Natural-language intent analysis
- Personalized recommendation ranking

## 13. Project Evolution

| Version | Architecture | Primary Focus |
|---|---|---|
| V1 | Hybrid Workflow and Agentic AI | Initial recommendation system |
| V2 | Workflow Architecture | Structured and controlled execution |
| V3 | Single-Agent Architecture with Guardrails | Agent autonomy and reliability |
| V4 | Multi-Agent Architecture | Responsibility separation, orchestration, and personalization |
