# Tea-Express V2 — Workflow-based Architecture

English | [한국어](README.ko.md)

## 1. Overview

Tea-Express is an AI-powered recommendation system designed to discover tea houses and tea-related experiences in Korea based on users' interests and preferences.

V2 explores a workflow-based alternative to the hybrid architecture implemented in V1. It separates LLM-based interpretation and planning from deterministic Python operations to provide greater control over execution order, external tool usage, evidence validation, and candidate assessment.

The system collects web-based evidence, evaluates candidates against eight assessment criteria, investigates unresolved criteria, and generates a final ranking with traceable supporting evidence.

### Current Implementation Scope

The current implementation is a proof of concept focused on Insadong, Seoul, a district known for traditional Korean tea culture.

Although the workflow accepts configurable target regions, development experiments and historical execution results have been limited to Insadong. Generalisation to other regions has not yet been evaluated.

The primary focus of this version is architectural design, evidence validation, uncertainty handling, and controlled tool execution rather than geographical coverage.

## 2. Problem Statement

The development of V1 raised several questions regarding the reliability and controllability of LLM-based recommendation systems:

- How can external tool usage be controlled without relying primarily on LLM instructions?
- How can generated assessments remain connected to their original evidence?
- How should the system handle insufficient, outdated, or conflicting information?
- How can additional research be directed toward unresolved assessment criteria?
- How can intermediate assessments and subsequent changes be preserved for inspection?

V2 addresses these questions through explicit workflow orchestration, structured validation, bounded tool execution, and evidence-based reassessment.

The objective is to improve architectural controllability and traceability rather than assume that a workflow-based architecture is inherently more accurate or less expensive.

## 3. System Architecture

The main workflow consists of 26 sequential execution nodes, including seven LLM-based stages.

LLM agents perform query generation, candidate extraction, evidence interpretation, assessment, and follow-up planning. Python controls execution order, external API requests, validation, candidate selection, state management, and ranking.

```mermaid
flowchart TD
    A["User Configuration"] --> B["Query Generation"]
    B --> C["Query Validation & Web Search"]
    C --> D["Candidate Extraction"]
    D --> E["Deduplication & Candidate IDs"]
    E --> F["Initial Evidence Quality Assessment"]
    F --> G["Quote Validation & Evidence ID Preparation"]
    G --> H["Initial Assessment"]
    H --> I["Evidence ID Resolution & Fit Aggregation"]
    I --> J["Top-K Candidate Selection"]
    J --> K["Follow-up Target Selection"]
    K --> L["Follow-up Planning"]
    L --> M["Plan Validation & Bounded Tool Execution"]
    M --> N["Reassessment Preparation"]
    N --> O["Follow-up Evidence Quality Assessment"]
    O --> P["Quote Validation & Evidence ID Preparation"]
    P --> Q["Reassessment"]
    Q --> R["Evidence ID Resolution"]
    R --> S["Final Fit Aggregation & Reranking"]
    S --> T["Visit Information"]
    T --> U["Final Results"]

    classDef llm fill:#EDE9FE,stroke:#7C3AED,color:#312E81
    classDef python fill:#CCFBF1,stroke:#0D9488,color:#134E4A
    classDef io fill:#F1F5F9,stroke:#64748B,color:#334155

    class B,D,F,H,L,O,Q llm
    class C,E,G,I,J,K,M,N,P,R,S,T python
    class A,U io
```

Purple nodes represent LLM-based tasks, while green nodes represent Python-controlled operations.

The diagram groups related implementation nodes for readability.

### Responsibility Separation

| LLM | Python |
|---|---|
| Search query generation | Query validation and execution |
| Candidate extraction | Deduplication and candidate ID assignment |
| Evidence interpretation | Exact quotation and source validation |
| Initial assessment | Evidence ID resolution and fit aggregation |
| Follow-up planning | Plan validation and request limits |
| Evidence reassessment | Final ranking and change tracking |

The LLM agents do not directly invoke external search tools in the main workflow. External tool requests are executed through Python-controlled stages.

## 4. Assessment Framework

Candidates are evaluated against eight criteria across four preference segments.

| Segment | Focus | Assessment Criteria |
|---|---|---|
| S2 | Tea-related activities | `tea_walk`, `tea_exhibition_craft` |
| S3 | Relaxation and social experience | `rest`, `conversation_company` |
| S4 | Korean tea culture | `korean_tea_learning`, `korean_tea_experience` |
| S5 | Tea expertise and tasting | `tea_expertise`, `guided_tasting` |

Each assessment contains a status, evidence strength, supporting reason, and evidence reference where applicable.

### Assessment Status

| Status | Meaning |
|---|---|
| `supported` | Available evidence supports the criterion. |
| `contradicted` | Available evidence contradicts the criterion. |
| `unknown` | Available evidence is insufficient for a supported or contradicted assessment. |

### Evidence Strength

| Strength | Meaning |
|---|---|
| `strong` | Strong evidence satisfying the relevant assessment rubric. |
| `moderate` | Sufficient but less direct evidence. |
| `weak` | Related but insufficient evidence. |
| `none` | No relevant evidence available. |

The implementation validates permitted combinations of assessment status and evidence strength.

For example, `supported` cannot be combined with `weak`, and `unknown / none` cannot reference an evidence ID.

## 5. Key Features

### 5.1 Deterministic Workflow Orchestration

The workflow explicitly defines the sequence of LLM-based and Python-based operations.

This makes execution order and validation boundaries inspectable and reduces dependence on autonomous LLM decisions regarding tool execution.

The workflow structure is deterministic, although individual LLM outputs may still vary.

### 5.2 Evidence Quality Validation

Collected evidence is assessed according to its relationship with the candidate and target region.

Place matching is classified as:

- `matched`
- `contextual`
- `mismatched`
- `unknown`

Python checks whether quotations returned by the LLM actually occur in the collected source content.

Invalid individual quotations can be excluded while valid quotations are retained. Invalid core identification evidence can trigger source-level rejection or an exception, depending on the configured policy.

Contextual evidence is restricted to the relevant S2 criteria.

Original source content is retained separately from the evidence selected for assessment.

### 5.3 Evidence ID and Source ID Resolution

Instead of requiring the LLM to reproduce quotations and URLs, the workflow assigns identifiers to available evidence and sources.

Example:

```text
Candidate ID: place_001
Evidence ID:  place_001:e001
Source ID:    place_001:s001
```

The LLM returns identifiers, which Python resolves into the corresponding original quotations and URLs.

The validation layer rejects invalid references and references belonging to other candidates.

This mechanism improves structural traceability but does not independently establish the semantic correctness of an assessment.

### 5.4 Uncertainty and Evidence Recency

Assessment status, evidence strength, evidence recency, and current availability are represented separately.

The system distinguishes between:

- Evidence within the configured recency window.
- Evidence older than the configured window.
- Unknown publication dates.
- Conflicting publication dates.
- Absence of evidence.

Current availability remains `unverified` even when the supporting evidence was recently published.

Insufficient evidence is represented as `unknown` rather than automatically being interpreted as a negative assessment.

### 5.5 Bounded Follow-up Investigation

Follow-up research focuses on unresolved assessment criteria.

| Assessment Status | Evidence Strength | Priority |
|---|---|---|
| `unknown` | `none` | High |
| `unknown` | `weak` | Medium |

The workflow validates follow-up plans before executing external requests.

Additional tool requests are limited to three per candidate, including failed requests.

Duplicate requests within a candidate's follow-up plan are rejected.

### 5.6 Reassessment and Reranking

Candidates are initially ranked according to their assessment results before additional investigation.

After follow-up research, the system reassesses the available evidence and recalculates candidate fit.

The final ranking prioritizes:

1. A higher number of supported criteria.
2. A lower number of contradicted criteria.
3. Original relative input order when scores are tied.

Previous assessments and changes in assessment status or evidence strength are preserved for inspection.

### 5.7 API Usage Tracking

The implementation records:

- Gemini input tokens.
- Gemini output tokens.
- Gemini total tokens.
- Tavily search requests.
- Tavily extraction requests.

An estimated cost calculation is available using user-supplied pricing parameters.

Under the default configuration:

| Parameter | Value |
|---|---:|
| Target regions | 1 |
| Preference segments | 4 |
| Queries per region and segment | 1 |
| Selected candidates | Up to 5 |
| Follow-up requests per candidate | Up to 3 |
| Initial search requests | 4 |
| Maximum follow-up requests | 15 |
| Theoretical maximum Tavily request attempts | 19 |

This limit applies to application-level search and extraction request attempts under the default configuration. It does not represent actual billing credits, provider-level retries, or total system cost.

### 5.8 Visit Information and Optional Human Review

The workflow generates map search URLs and preserves available opening-hours evidence without assuming that the information is currently valid.

An optional Google Places integration supports manually confirmed place linking and retrieval of regular opening hours.

Separate historical scripts also demonstrate manual review, assessment correction, and recovery from saved intermediate results.

These scripts are not automatically executed as part of the main workflow.

## 6. Design Decisions

| Design Decision | Rationale | Trade-off |
|---|---|---|
| Explicit workflow orchestration | Make execution order and control boundaries inspectable | Reduced flexibility compared with autonomous agents |
| Python-controlled tool execution | Validate requests and enforce investigation limits | Additional implementation complexity |
| ID-based evidence references | Preserve original quotations and URLs | Requires identifier management and resolution |
| Separate assessment status and evidence strength | Represent uncertainty more explicitly | More complex assessment schema |
| Initial ranking before follow-up research | Focus investigation on selected candidates | Potentially relevant candidates may be excluded early |
| Separate evidence recency and current availability | Avoid treating historical information as currently verified | Additional verification is still required |
| Deterministic fit aggregation | Make ranking logic transparent | Evidence strength and recency are not directly weighted |
| Intermediate state preservation | Support debugging and historical result inspection | Increased storage and maintenance requirements |

## 7. V1 vs V2

| Dimension | V1 — Hybrid Architecture | V2 — Workflow-based Architecture |
|---|---|---|
| Execution control | Combination of agentic and Python-controlled operations | Explicit sequential workflow |
| LLM autonomy | Relatively higher | Restricted to designated tasks |
| Tool execution | Agent-directed with Python budget controls | Python-controlled |
| Evidence handling | Existing evidence validation mechanisms | Explicit quality assessment and ID resolution stages |
| Follow-up research | Agent-directed investigation with constraints | Structured priority-based planning and execution |
| Ranking | Python-based | Initial ranking followed by reassessment and reranking |
| Primary design focus | Combining agent flexibility with programmatic control | Explicit execution control and evidence traceability |

This comparison describes architectural differences rather than measured performance differences.

A controlled comparison of accuracy, latency, reliability, and API costs has not yet been conducted.

## 8. Project Structure

```text
02-workflow-based/
├── README.md
├── README.ko.md
├── requirements.txt
├── .gitignore
│
├── tea_search_workflow/
│   ├── .env.example
│   ├── __init__.py
│   ├── agent.py
│   ├── run_collection.py
│   ├── ranking.py
│   ├── id_links.py
│   ├── usage_tracker.py
│   ├── visit_info.py
│   ├── check_map_hours.py
│   ├── test_currentness.py
│   ├── test_follow_up.py
│   ├── test_id_links.py
│   ├── test_initial_assessment.py
│   ├── test_map_hours.py
│   ├── test_quality_connection.py
│   ├── test_quality_quotes.py
│   ├── test_reassessment.py
│   ├── test_visit_info.py
│   └── experiments/
│
├── examples/
│   ├── README.md
│   ├── README.ko.md
│   ├── 01_evidence_id_validation.json
│   ├── 02_quote_extraction_comparison.json
│   └── 03_offline_finalization.json
│
└── docs/
    ├── workflow_status.md
    ├── workflow_status.en.md
    ├── development_notes.md
    └── development_notes.ko.md
```

### Core Modules

| Module | Responsibility |
|---|---|
| `agent.py` | Workflow definition, LLM instructions, tool execution, and evidence validation |
| `run_collection.py` | Workflow execution, session configuration, and output persistence |
| `ranking.py` | Assessment rubrics, deduplication, fit aggregation, recency handling, and ranking |
| `id_links.py` | Evidence and source ID preparation, validation, and resolution |
| `usage_tracker.py` | API usage tracking and estimated cost calculation |
| `visit_info.py` | Evidence-based visit information and map search URL generation |
| `check_map_hours.py` | Optional Google Places integration |

Historical diagnostic and experimental scripts are documented in [experiments](tea_search_workflow/experiments/README.md).

## 9. Installation and Usage

### 9.1 Navigate to the V2 Directory

```bash
cd 02-workflow-based
```

### 9.2 Create a Virtual Environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source .venv/bin/activate
```

### 9.3 Install Dependencies

```bash
python -m pip install -r requirements.txt
```

Check installed dependency compatibility:

```bash
python -m pip check
```

### 9.4 Configure Environment Variables

Copy `tea_search_workflow/.env.example` to `tea_search_workflow/.env`.

Windows PowerShell:

```powershell
Copy-Item tea_search_workflow/.env.example tea_search_workflow/.env
```

macOS / Linux:

```bash
cp tea_search_workflow/.env.example tea_search_workflow/.env
```

Configure the required API keys:

```dotenv
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=your_google_api_key
TAVILY_API_KEY=your_tavily_api_key

# Optional Google Places integration
GOOGLE_MAPS_API_KEY=your_google_maps_api_key
```

Do not commit the `.env` file or actual API keys.

### 9.5 Run the Main Workflow

```bash
python -m tea_search_workflow.run_collection
```

The default configuration investigates Insadong using one search query per preference segment and selects up to five candidates for follow-up research.

Configuration values can be adjusted in `run_collection.py`.

Intermediate and final results are saved in timestamped directories under `tea_search_workflow/outputs/`.

**Running the main workflow invokes external APIs and may incur costs.**

## 10. Testing

The project includes nine regression test modules covering assessment validation, evidence traceability, investigation limits, uncertainty handling, ranking, and visit information.

| Test Module | Coverage |
|---|---|
| `test_currentness.py` | Evidence recency and current availability |
| `test_follow_up.py` | Mocked tool execution, investigation priorities, and request limits |
| `test_id_links.py` | Evidence and source ID resolution |
| `test_initial_assessment.py` | Assessment validation, aggregation, and candidate selection |
| `test_map_hours.py` | Mocked Google Places integration |
| `test_quality_connection.py` | Evidence quality and workflow-stage integration |
| `test_quality_quotes.py` | Individual quotation and source-level validation |
| `test_reassessment.py` | Reassessment, change tracking, and reranking |
| `test_visit_info.py` | Opening-hours evidence and map search URLs |

### Run Regression Tests

Execute the following commands from the `02-workflow-based` directory:

```bash
python -m tea_search_workflow.test_currentness
python -m tea_search_workflow.test_follow_up
python -m tea_search_workflow.test_id_links
python -m tea_search_workflow.test_initial_assessment
python -m tea_search_workflow.test_map_hours
python -m tea_search_workflow.test_quality_connection
python -m tea_search_workflow.test_quality_quotes
python -m tea_search_workflow.test_reassessment
python -m tea_search_workflow.test_visit_info
```

### Validation Results

All nine regression test modules passed in the reviewed environment in December 2026.

The installed environment also passed `pip check`.

These tests use local fixtures and mocked external tool execution. They do not require a live end-to-end recommendation run.

Passing these tests establishes the tested implementation behavior, not overall recommendation accuracy or LLM reliability.

## 11. Historical Experiments

Selected development results from September 2026 are available in the [examples directory](examples/README.md).

| Experiment | Observed Result |
|---|---|
| Evidence ID validation | Five candidates, 12 mocked tool requests, and zero real Tavily requests |
| Evidence quotation extraction | Extracted quotations increased from one to six for a selected candidate |
| Assessment comparison | Supported criteria increased from zero to three for the same candidate |
| Offline finalization | Five candidates processed without additional API calls during finalization |

These examples are condensed historical results rather than controlled benchmark measurements.

The increase in supported assessments does not independently establish improved recommendation accuracy.

Zero Tavily requests also does not imply zero total LLM usage or experiment cost.

Additional design decisions, historical investigations, and portfolio preparation changes are documented in [Development Notes](docs/development_notes.md).

## 12. Limitations

- LLM-based assessments remain subject to output variability.
- Exact quotation matching does not guarantee semantic relevance or factual correctness.
- The fixed workflow may execute stages that are unnecessary for some inputs.
- Follow-up plans are not dynamically revised after every tool response.
- Candidate deduplication relies primarily on normalized names and addresses.
- Ranking does not directly weight evidence strength or recency.
- Candidate IDs are local to an execution rather than persistent cross-run identifiers.
- Current activity availability and opening hours are not automatically verified.
- Historical experiment scripts depend on previously saved outputs and may require adaptation.
- A complete end-to-end rerun using the latest assessment instructions has not been performed during portfolio preparation.
- Comparative performance against V1 remains unverified.

## 13. Future Improvements

Potential extensions include:

- Controlled comparison of hybrid, workflow-based, single-agent, and multi-agent architectures.
- Repeated-run evaluation of LLM output consistency.
- Human-annotated benchmarks for evidence relevance and assessment accuracy.
- Measurement of latency, token usage, tool requests, and total execution cost.
- More robust entity resolution and persistent place identifiers.
- Evidence-strength-aware and recency-aware ranking.
- Conditional workflow execution and adaptive investigation strategies.
- Improved checkpoint management and recovery.
- More comprehensive semantic evidence validation.

These are proposed research and engineering directions rather than currently implemented features.

## 14. Technology Stack

| Technology | Purpose | Reviewed Version |
|---|---|---|
| Python | Workflow control, validation, and data processing | 3.14.6 |
| Google ADK | Agent and workflow orchestration | 2.8.0 |
| Google GenAI SDK | Gemini integration | 2.22.0 |
| Gemini | LLM-based interpretation and assessment | Configured as `gemini-3.6-flash` |
| Tavily Python | Web search and page extraction | 0.8.1 |
| Python-dotenv | Environment-variable management | 1.2.3 |
| unittest / unittest.mock | Regression testing and mocked execution | Python standard library |
| Google Places API | Optional place linking and opening-hours retrieval | Optional integration |

The dependency versions reflect the environment used for regression testing in December 2026, rather than a reconstruction of the original development environment.

A clean-environment installation and live API compatibility check have not yet been performed.

---

Part of the Tea-Express project exploring different architectural approaches to AI-powered recommendation systems.
