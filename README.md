# Tea-Express — Exploring Reliable AI Recommendation Architectures 🍵

**English** | [한국어 버전](README.ko.md)

## 1. Project Overview

Tea-Express is an experimental AI-powered recommendation system designed to help users discover Korean tea houses, tea-related activities, and cultural experiences based on their individual preferences.

The project explores four architectural approaches to building an LLM-based recommendation system, with particular attention to evidence grounding, execution control, uncertainty handling, and system reliability.

Rather than focusing solely on generating recommendations, Tea-Express investigates how different architectural designs influence the way information is retrieved, evaluated, verified, and transformed into recommendation decisions.

## 2. Motivation

LLM-based recommendation systems can generate fluent and convincing responses even when the underlying evidence is incomplete or insufficient.

During the development of Tea-Express, several challenges emerged:

- Recommendations insufficiently supported by collected evidence
- Inconsistency between intermediate evaluations and final outputs
- Difficulty verifying the relationship between quotations and original sources
- Repeated tool calls and potentially unnecessary API costs
- Limited control over agent execution and termination
- Difficulty distinguishing confirmed information from uncertainty

These challenges motivated the exploration of different system architectures and reliability-oriented execution mechanisms.

## 3. Project Objectives

- Develop an evidence-based recommendation system.
- Explore alternative LLM application architectures.
- Separate recommendation suitability from evidence quality.
- Preserve uncertainty when information is insufficient.
- Introduce deterministic validation and execution controls.
- Improve the traceability of intermediate decisions.
- Establish a foundation for future controlled architectural comparisons.

## 4. Project Scope

The initial proof of concept focuses on tea houses and tea-related experiences in Insadong, Seoul, South Korea.

The project considers four broad user preference categories:

| Preference category | Evaluation criteria |
|---|---|
| Cultural exploration | Tea and walking, tea and exhibitions or crafts |
| Relaxation and socialising | Rest, conversation and companionship |
| Korean tea culture | Korean tea learning, Korean tea experiences |
| Tea expertise | Tea expertise and guidance, guided tasting |

The geographical scope remains limited. The project is an experimental recommendation system rather than a production-ready travel or cultural discovery platform.

## 5. Architectural Exploration

Tea-Express preserves four architectural versions developed during the project.

| Version | Architecture | Primary focus | Documentation |
|---|---|---|---|
| V1 | Hybrid Architecture | Combining predefined workflows with agentic execution | [V1 README](01-hybrid-architecture/README.md) |
| V2 | Workflow-Based Architecture | Explicit execution stages and deterministic control | [V2 README](02-workflow-based/README.md) |
| V3 | Single-Agent Architecture | LLM-driven reasoning and tool use within one agent | [V3 README](03-single-agent/README.md) |
| V4 | Multi-Agent Architecture | Specialised agents, explicit contracts, and reliability-oriented orchestration | [V4 README](04-multi-agent/README.md) |

The version numbers represent the development sequence and architectural exploration. They do not represent a validated ranking of system performance.

## 6. Architecture Overview

```mermaid
flowchart TD
    T[Tea-Express Architecture Exploration]

    T --> V1[V1 Hybrid Architecture]
    T --> V2[V2 Workflow-Based Architecture]
    T --> V3[V3 Single-Agent Architecture]
    T --> V4[V4 Multi-Agent Architecture]

    V1 --> A[Workflow and Agentic Execution]
    V2 --> B[Explicit Execution Stages]
    V3 --> C[Centralised Agent Reasoning]
    V4 --> D[Specialised Agents and Python Orchestration]

    A --> G[Evidence-Based Recommendations]
    B --> G
    C --> G
    D --> G
```

All four versions share the same general recommendation domain but explore different approaches to execution, reasoning, and validation.

## 7. Version Details

### V1 — Hybrid Architecture

V1 explores the combination of predefined workflow components and agentic execution.

The architecture investigates how structured execution and flexible LLM reasoning can coexist within a recommendation system.

Primary focus:

- Initial recommendation pipeline development
- Integration of external search and LLM reasoning
- Combination of workflow-based and agentic execution
- Exploration of execution-control challenges

[Explore V1](01-hybrid-architecture/README.md)

### V2 — Workflow-Based Architecture

V2 places greater emphasis on explicit execution stages and deterministic workflow control.

The architecture contains 26 sequential nodes, including seven LLM-based stages, with external tool execution controlled through Python.

Key features:

- Explicit workflow execution
- Eight predefined evaluation criteria
- Evidence and source identifiers
- Separation of evaluation status and evidence strength
- Evidence recency tracking
- Source quotation verification
- Initial candidate evaluation and selection
- Bounded additional research
- Re-evaluation and reranking
- API usage tracking
- Intermediate result traceability

The additional research mechanism permits up to three additional research operations per candidate.

Nine regression test modules passed during the documented verification process.

[Explore V2](02-workflow-based/README.md)

### V3 — Single-Agent Architecture

V3 explores an architecture in which a single LLM agent manages multiple recommendation-related responsibilities.

The architecture investigates the flexibility of agent-driven reasoning and tool use without relying entirely on predefined workflow stages.

Primary focus:

- Centralised agent reasoning
- Agent-driven information retrieval
- Evidence-based evaluation
- Tool-use decisions
- Recommendation generation

The development process also highlighted challenges related to evidence grounding, repeated tool calls, and consistency between intermediate judgments and final outputs.

The historical Single-Agent implementation is preserved as a separate architectural version.

[Explore V3](03-single-agent/README.md)

### V4 — Multi-Agent Architecture

V4 separates major recommendation responsibilities into specialised LLM agents coordinated by a Python-based Main Orchestrator.

The four specialised agents are:

- Intent Agent
- Search Agent
- Evaluation Agent
- Reviewer Agent

The Main Orchestrator controls execution order, intermediate validation, execution budgets, retry conditions, source quotation verification, and deterministic recommendation decisions.

Key features:

- Explicit agent responsibilities and contracts
- Structured natural language intent analysis
- Sequential multi-agent orchestration
- Search and page-read budgets
- Bounded agent execution attempts
- Retry and fail-fast mechanisms
- Cross-agent structural validation
- Source quotation verification
- Reviewer-based decision controls
- Standalone personalized scoring

Personalized scoring is partially implemented and is not yet integrated into the main recommendation pipeline.

[Explore V4](04-multi-agent/README.md)

## 8. Architectural Trade-offs

The following comparison describes architectural design characteristics rather than experimentally measured performance.

| Dimension | V1 Hybrid | V2 Workflow | V3 Single-Agent | V4 Multi-Agent |
|---|---|---|---|---|
| Execution approach | Mixed | Predefined workflow | Agent-driven | Python-orchestrated agents |
| Responsibility allocation | Mixed | Workflow stages | Centralised agent | Specialised agents |
| Control mechanism | Workflow and agent logic | Explicit execution stages | Agent reasoning and tool use | Deterministic orchestration |
| Primary design focus | Combining flexibility and structure | Predictable execution | Flexible reasoning | Responsibility separation and reliability controls |
| Potential trade-off | Mixed control complexity | Workflow rigidity | Execution variability | Coordination and contract complexity |

Each architecture represents a different design choice.

A more complex architecture does not necessarily produce better recommendations, lower costs, or greater reliability.

Controlled experiments are required to establish these differences empirically.

## 9. Reliability-Oriented Design

Reliability is a central theme of the Tea-Express project.

The architectural exploration considers several complementary mechanisms.

### Evidence Grounding

Recommendation claims should be associated with identifiable evidence rather than relying solely on LLM-generated reasoning.

### Uncertainty Handling

Insufficient evidence should remain uncertain rather than being automatically interpreted as positive or negative suitability.

### Structural Validation

Intermediate outputs should be checked against expected data structures and permitted values.

### Source Verification

Quotation matching provides a mechanism for checking whether cited text appears in collected source content.

This does not independently establish source credibility or semantic correctness.

### Execution Control

Explicit execution budgets, retry policies, and termination conditions can help limit uncontrolled execution.

### Review and Decision Separation

Separating evaluation, review, and final decision logic provides additional opportunities to detect inconsistent or unsupported conclusions.

These mechanisms are implemented to different extents across the four versions.

## 10. Testing and Validation

The project preserves test files, historical fixtures, and documented validation results where available.

### V2 — Workflow-Based Architecture

- Nine regression test modules passed.
- Validation focused on workflow behaviour, evidence handling, bounded additional research, and related execution controls.

### V4 — Multi-Agent Architecture

| Metric | Initial results | Latest results |
|---|---:|---:|
| Passed offline test files | 15 | 21 |
| Failed offline test files | 6 | 0 |
| Offline test file pass rate | 71.4% | 100% |
| Live API tests not executed | 5 | 5 |

The six initial V4 failures resulted from outdated mock runners that did not accommodate the Intent Agent.

The affected test files were corrected without changing the core agent implementation or orchestration logic.

The latest result combines the original 15 passing files and the successful re-execution of the six corrected files. A complete post-correction regression run was not performed.

The V2 and V4 test results should not be directly compared as performance scores because the architectures have different test suites and validation objectives.

Detailed results: [V4 Test Results](04-multi-agent/TEST_RESULTS.md)

## 10.1 V1–V4 Benchmark Results

A controlled benchmark compared all four architectures using five meaning-equivalent queries across Easy, Medium, and Hard difficulty. Failed executions were retained, smoke tests were excluded, and 61 produced recommendations were assessed using common external requirements rather than each system's internal evaluation labels.

| Version | Non-error execution | Avg. time | Avg. observed tokens | Supported Pass | Cases with ≥1 Supported Pass |
|---|---:|---:|---:|---:|---:|
| V1 Hybrid | 5/5 (100%) | 49.963 sec | 36,333 | 20/41 (48.8%) | 5/5 |
| V2 Workflow | 2/5 (40%) | 202.334 sec | 89,233 | 1/7 (14.3%) | 1/5 |
| V3 Single-Agent | 5/5 (100%) | 231.267 sec | 554,793* | 7/11 (63.6%) | 4/5 |
| V4 Multi-Agent | 2/5 (40%) | 88.030 sec** | 83,899 | 2/2 (100%) | 2/5 |

\* V3 token measurements cover observed Main Agent usage. Unmeasured Reviewer tokens were not estimated.
\** V4's all-run average is reduced by early failures. Its two non-error runs both ended with a `partial` pipeline status.

Key findings:

- **V1** was the fastest and most stable high-recall baseline, but produced more unsupported or contradicted recommendations.
- **V2** showed the lowest execution stability and the weakest externally supported yield under the tested configuration.
- **V3** provided the strongest balance of execution reliability, externally supported quality, and query coverage, at substantially higher token cost.
- **V4** showed high conditional precision on a very small output set, but search-budget and validation failures limited end-to-end coverage.

The current default recommendation is **V3 for evidence-sensitive results** and **V1 for fast exploratory candidate discovery**. V4 remains promising for selective high-precision output after improving budget robustness without weakening its guardrails.

- [Full benchmark report](benchmark/V1_V4_BENCHMARK_REPORT.md)
- [Run-level metrics](benchmark/benchmark_run_log.csv)
- [External scoring summary](benchmark/external_scoring/final/external_scoring_by_version.csv)

> Supported Pass rates are conditional on recommendations actually produced. They must be interpreted together with execution success and case coverage. Each version–case combination was executed once, so run-to-run variance was not measured.

## 11. Repository Structure

```text
Tea-Express/
├── README.md
├── README.ko.md
├── .gitignore
├── .env.example
│
├── 01-hybrid-architecture/
│   ├── README.md
│   ├── README.ko.md
│   └── ...
│
├── 02-workflow-based/
│   ├── README.md
│   ├── README.ko.md
│   └── ...
│
├── 03-single-agent/
│   ├── README.md
│   ├── README.ko.md
│   └── ...
│
└── 04-multi-agent/
    ├── README.md
    ├── README.ko.md
    ├── TEST_RESULTS.md
    ├── TEST_RESULTS.ko.md
    ├── requirements.txt
    └── tea_search_Multi_agenticAI/
```

Each version is maintained separately to preserve its architectural characteristics and historical implementation.

Refer to the version-specific documentation for detailed file structures, dependencies, and execution instructions.

## 12. Technology Stack

| Category | Technology |
|---|---|
| Programming language | Python |
| Agent framework | Google Agent Development Kit (ADK) |
| LLM integration | Gemini API |
| External information retrieval | Tavily API |
| Data exchange | JSON |
| Configuration | python-dotenv |
| Testing | Python assertions, mock runners, unittest.mock |
| Development environment | Visual Studio Code |
| Version control | Git and GitHub |

Specific technologies and implementation details may vary across architectural versions.

## 13. Getting Started

Clone or download the repository and navigate to the architectural version you wish to explore.

Follow the corresponding README for installation, environment configuration, and execution instructions.

Live execution may require Gemini and Tavily API credentials.

Actual API credentials must not be committed to the repository.

Some historical test files invoke external APIs. Review individual test files before execution to avoid unintended API usage and costs.

## 14. Current Limitations

- The initial geographical scope is limited to Insadong.
- Real-world recommendation quality has not been systematically benchmarked.
- Structural validation does not guarantee semantic correctness.
- Source quotation verification does not guarantee source credibility or current availability.
- Historical test coverage differs between architectural versions.
- Personalized scoring in V4 is not integrated into the final recommendation pipeline.
- Actual API cost, latency, and repeated-run consistency have not been compared under controlled conditions.
- No architectural version has been demonstrated to outperform all other versions.

## 15. Future Research Directions

Tea-Express provides a foundation for further investigation into LLM-based system reliability.

Potential research directions include:

- Controlled comparison of the four architectural approaches
- Repeated-run consistency analysis
- Evidence grounding and hallucination evaluation
- Agent failure detection and classification
- Abstention and termination policies
- Tool-use reliability
- API cost and latency analysis
- Personalized recommendation evaluation
- Budget-aware targeted information retrieval
- Expansion of geographical coverage

Future comparisons should use consistent scenarios, evaluation criteria, execution budgets, and measurement procedures.

## 16. Project Significance

Tea-Express documents an architectural exploration of AI recommendation systems, from hybrid and workflow-based approaches to single-agent and multi-agent designs.

The project demonstrates the practical challenges of building systems that combine LLM reasoning, external information retrieval, structured evaluation, and deterministic execution controls.

Its main contribution is not a claim that one architecture is universally superior, but the preservation of alternative implementations, technical design decisions, observed failures, and validation mechanisms.

The project serves as a portfolio of experimental AI system development and a foundation for future research into agent reliability.

## Author

**Hyeonjeong Yoon**

Master's student in Advanced Analytics — Big Data

SGH Warsaw School of Economics
