# Tea-Express V5 Architecture Design

**Status:** Design draft — not implemented or benchmarked  
**Version:** V5 (LangGraph-based Adaptive Multi-Agent Architecture with a ReAct Main Orchestrator)

## 1. Project Overview

Tea-Express recommends tea houses and tea-related experiences in Korea to Korean and international users, based on location, activities, atmosphere, and preferences. V5 focuses on Seoul and integrates an existing SQLite tea-house database. Earlier iterations are V1 Hybrid, V2 Workflow-based, V3 Single-Agent, and V4 Multi-Agent. The objective of V5 is to select execution paths appropriate to individual requests rather than execute every agent for every request.

## 2. Motivation and Limitations of V4

V4 uses Google ADK, Gemini, Tavily, and Python. Its actual `main_orchestrator.py` executes Intent → Search → Evaluation → evaluation validation → source verification → Reviewer → pipeline validation → decision → personalized ranking. Search has `search_places` and `read_page`; intent, evaluation, and reviewer agents have no tools. The system already has principles, contracts, source checking, retry, budgets, eligibility rules, and ranking. These are valuable and should be preserved.

The fixed execution order is inefficient for potentially simple factual requests and makes adaptive recovery cumbersome. Intermediate values are largely local variables, while `collected_sources` and benchmark usage are global; this may complicate concurrent execution. The current pipeline passes `required_criteria=set()` to `decide_candidate`, even though the decision function supports required criteria. V4 measures token usage but does not enforce a global token cap. Its active budget defaults to six searches, six page reads, and two attempts per agent stage; retries cover timeout and connection errors. Source verification checks whether a quote appears verbatim in previously collected page content; a search summary alone is not equivalent to verified page evidence.

## 3. V5 Design Objectives

- **Adaptive orchestration:** choose agents and tools from the request and current state, not a single fixed workflow.
- **Controlled agent autonomy:** let the ReAct orchestrator propose actions; deterministic policies enforce permitted transitions, validation, budgets, and termination.
- **Database-assisted retrieval:** use SQLite when appropriate and retrieve targeted web evidence when data is missing, stale, or contradictory.
- **Reliability preservation:** reuse evaluation criteria, independent review, evidence verification, eligibility and ranking rules; distinguish hard constraints from preferences.
- **Continuous data enrichment:** persist permitted, verified factual data through a controlled update path, separate from recommendation judgments.
- **Measurability:** compare reliability, costs, and latency without presuming V5 outperforms V4.

## 4. Overall Architecture

```mermaid
flowchart TD
    START([User request]) --> I[Intent analysis and validation]
    I --> O[ReAct Main Orchestrator]
    O <--> ST[(Run-scoped Shared State)]
    O --> P{Action policy and routing}
    P -->|Retrieve or explore| R[DB tools or Search Agent]
    P -->|Assess| E[Evaluation Agent]
    P -->|Verify| V[Evidence verification]
    P -->|Review| W[Reviewer Agent]
    P -->|Correct intent| I
    R --> X[Validate result and update state]
    E --> X
    V --> X
    W --> X
    X --> O
    R -->|New factual evidence| Q[Stage enrichment proposal]
    Q --> H{Validated and approved?}
    H -->|Yes| DB[(Tea House SQLite DB)]
    H -->|No| M[Pending or manual review]
    DB --> R
    P -->|Finalize| F[Deterministic eligibility and answer or ranking]
    P -->|Stop or abstain| Y[Partial or abstained response]
    F --> Z([Final response])
    Y --> Z
```

LangGraph manages the main graph, state, conditional routing, and bounded cycles. LangChain supplies model/tool interfaces and the agent loop building blocks; integration with Gemini must be confirmed. Existing ADK agents may initially be wrapped as graph nodes and later migrated if justified. The design has no separate termination-decision node: the orchestrator proposes the next action and the policy router enforces continuation or termination. On a correctable invalid action, record the error and replan within budget; otherwise terminate safely.

Simple factual questions can skip qualitative evaluation and the LLM reviewer **only** if deterministic checks establish enough relevant, current evidence. Complex recommendations retain applicable independent review. The DB is a data source, not proof of completeness or correctness.

## 5. Component Responsibilities

| Component | Responsibility | V5 treatment |
|---|---|---|
| Main Orchestrator | Select next allowed action from current state | Replace fixed sequence with bounded ReAct-style supervisor |
| Intent analysis | Parse location, preferences, hard requirements, task type | Reuse and extend contract |
| Search Agent | Targeted web discovery and page retrieval | Reuse role and tools; bounded execution |
| Evaluation Agent | Evaluate eight established criteria from evidence | Retain |
| Reviewer Agent | Independently assess evaluation/evidence consistency | Retain; invoke when required by policy |
| Evidence verification | Verify source, identity, freshness and quote/field support | Adapt V4 web verification to DB provenance |
| Validators | Validate inputs, state transitions, agent outputs and final answer | Retain/extend as mandatory Python checks |
| Decision & ranking | Deterministic eligibility, criteria weighting, or factual ordering | Retain and make task-specific |
| DB tool layer | Restricted reads and controlled writes | New |
| Harness | Budgets, retry, timeout, failure handling and logging | Reuse/extend |

Each agent keeps a Principle (purpose, constraints, evidence policy) and a Contract (typed inputs, outputs, errors, invariants). The supervisor has access only to registered actions. An agent may be wrapped as a callable tool or graph node; this does not make mandatory validation optional.

## 6. State Design

Proposed logical schema (not Python implementation). Nodes should receive only the relevant projection of state; all data is isolated by run ID. Store large raw pages separately and refer to them by evidence IDs. Do not retain hidden model reasoning; retain concise action rationales and observable results.

| Group | Proposed fields | Lifecycle / owner |
|---|---|---|
| Input | `run_id`, `user_request` | Required at start; immutable |
| Intent | `search_intent`, `task_type`, `hard_constraints`, `preferred_criteria` | Required after intent; intent node |
| Retrieval | `candidates`, `evidence_refs`, `db_coverage`, `missing_requirements` | Conditional; retrieval and verification nodes |
| Assessment | `evaluations`, `review_results`, `verification_results` | Conditional; corresponding nodes |
| Control | `next_action`, `completed_steps`, `action_history`, `progress_signature`, `stop_reason` | Required during execution; router |
| Budget | `step_count`, `retry_counts`, `tool_calls`, `token_usage`, `deadline` | Required; budget controller |
| Errors | `errors`, `failure_reason` | Append operational failures; validators/router |
| Enrichment | `pending_update_refs` | Optional; enrichment service |
| Output | `status`, `recommendations`, `limitations`, `benchmark_metrics` | Required at termination; finalizer |

Use stable `tea_house_id` for DB entities and temporary IDs for web candidates until identity is resolved. Evidence references must link candidate, field or criterion, source, timestamp, and verification status. Keep one authoritative candidate/evidence collection instead of duplicating full DB and web results. Explicitly invalidate dependent assessments when intent, identity, or supporting evidence changes. Increment counters atomically, replace current decisions, and append event/error histories without duplicating events on retry. For the sequential MVP, do not introduce parallel writes. Checkpointing and thread-scoped memory may be added when resume or conversation continuity is required; the SQLite tea-house DB is distinct from graph checkpoints.

## 7. Node and Edge Design

| Node | Input → output | Routing / mandatory checks |
|---|---|---|
| `analyze_intent` | request → structured intent | Validate schema; clarify or correct ambiguity |
| `orchestrator` | state summary → proposed action and arguments | Validate action, required prerequisites and budget |
| `retrieve_db` | intent or candidate IDs → facts/evidence | Read-only lookup, validate returned data |
| `search_web` | search gaps → candidates/evidence | Allowed tools, budget, identity and source checks |
| `evaluate` | candidates/evidence/intent → criterion evaluations | Require sufficient input; validate outputs |
| `verify_evidence` | evidence/claims → verification status | Deterministic checks, record unknown/mismatch |
| `review` | validated assessments → reviews | Require relevant criteria and evidence; validate reviewer fit |
| `finalize` | verified state → result | Enforce eligibility, final claim validation, task-specific ordering |

Successful or recoverable node results update the state and return to the orchestrator. Fixed edges enforce the necessary input validation and output checks; conditional edges choose the next allowed node. Retryable errors can return to the same action under budget, while semantic failures trigger targeted recovery rather than identical retries. No unvalidated output reaches the user.

```mermaid
flowchart TD
    I[Validated intent] --> O[Orchestrator chooses action]
    O --> G{Policy allows action?}
    G -->|Tool or agent| A[Execute under budget]
    A --> V[Validate observation and update state]
    V --> O
    G -->|Correctable rejection| C[Record reason and replan]
    C --> O
    G -->|Finalization permitted| F[Answer or rank verified candidates]
    G -->|Budget exhausted or unrecoverable| P[Partial, abstained or error result]
```

Illustrative paths (not measured):

- **Simple factual:** “What is the cheapest tea house in Insadong?” → intent → DB price lookup → verified factual ordering. Compare equivalent prices/currency and state scope; if coverage is incomplete, say cheapest **among verified candidates**, not cheapest in all Insadong. If prices are unavailable, search targeted gaps.
- **Complex recommendation:** “A quiet place for conversation and Korean tea culture” → DB/search as needed → evaluation → verification → reviewer → eligibility and personalized ranking.
- **Review failure:** classify intent mismatch, insufficient evidence, source mismatch or evaluation error; choose targeted reanalysis, search, or reevaluation and invalidate affected results. Do not rerun every step automatically.

## 8. ReAct Agent Design

The ReAct pattern here is applied primarily to the **Main Orchestrator**, not universally to every agent. At each iteration it receives a compact observation of the state, proposes a registered action with arguments and a short rationale, policy validates the action, the node/tool executes, and the observation is recorded. The next decision is based on the updated state. The original intent, evaluation and reviewer roles remain specialized rather than open-ended tool loops.

| Action | Allowed when |
|---|---|
| `ANALYZE_INTENT` | Intent is absent, invalid or established to be wrong |
| `QUERY_DB` | Candidate discovery, facts, or provenance are required |
| `SEARCH_WEB` | Coverage or verified facts are insufficient/stale/conflicting, within scope |
| `EVALUATE` | A qualitative or multi-criterion assessment is needed |
| `VERIFY_EVIDENCE` | Unverified claims/evidence are present |
| `REVIEW` | Required independent review of a validated qualitative assessment |
| `FINALIZE` | Task-specific mandatory checks pass; no unresolved hard requirements |
| `ABSTAIN` | Adequate supported answer cannot be obtained; partial output if safe |

The router can automatically select obvious actions rather than paying for a model decision at every trivial step. It enforces prerequisites regardless of the model's proposal. Identical action/tool arguments and unchanged progress are tracked; repeated no-progress actions are rejected or terminated. The model cannot extend its own budget or skip mandatory checks.

## 9. Database and Tool Integration

The existing pipeline uses public datasets, public APIs and AI-assisted enrichment; Google/Kakao collection was tested but permanent integrated storage was excluded due to policy considerations. Existing tables confirmed in `data_pipeline/schema/schema.sql`: `tea_houses` (identity/basic information), `place_sources` (source records), `tea_house_details` (e.g. menu and price range), `collection_logs` (collection history), and `detail_evidence` (field-level provenance). Future evaluation persistence is optional and separate from facts.

| Tool | Input | Output | Typical exception / response |
|---|---|---|---|
| `search_tea_houses` | region, optional category, bounded limit | candidate IDs, names, addresses, status | empty results, invalid region/filter, DB error |
| `get_tea_house_details` | `tea_house_id`, allowlisted fields | factual fields including missing values | unknown ID, partial details |
| `get_tea_house_evidence` | `tea_house_id`, fields | field-level evidence, source and timestamps | missing/unverified evidence, stale record |
| `search_places` | validated search query | web results and source metadata | rate limit, timeout, empty |
| `read_page` | validated source URL | page content/reference | inaccessible page, timeout |
| `submit_data_enrichment` | candidate identity, field/value, evidence, source and date | pending proposal ID | ambiguous identity, unsupported value, source policy conflict |
| `apply_verified_update` | approved proposal ID | committed update or rejection | conflict, stale approval, transaction failure |

Common response contract: `status` (`success`, `partial`, `empty`, `error`), `data`, `missing_fields`, `limitations`, `errors`. Use parameterized SQL, read-only connection for query tools, allowlisted columns/filters, bounded results, and argument validation. Exact signatures, SQL mapping, provenance timestamp selection and field freshness thresholds will be confirmed during implementation.

Reviewer and evaluation may be exposed as callable agent interfaces, while `validate_state`, `validate_output`, evidence verification, eligibility and write validation are mandatory checks where applicable. Neither a model nor a general-purpose SQL tool may directly modify data. The apply operation is a restricted internal service, not an unrestricted supervisor action.

### Data recovery and feedback policy

| Situation | Next action | DB update |
|---|---|---|
| Sufficient current facts | Verify and answer | None |
| Missing fields | Targeted web search | Fill verified fields |
| Stale facts | Retrieve current evidence | Update after verification |
| No DB candidate | Discover on web | Add only after identity and deduplication checks |
| Conflicting facts | Resolve source/identity/date conflict | Update only if resolved; otherwise manual review |
| Insufficient evidence | Partial answer or abstention | No unsupported update |

```mermaid
flowchart TD
    DB[(Tea House DB)] --> R[Retrieve facts]
    R --> G{Adequate evidence?}
    G -->|Yes| A[Verified recommendation path]
    G -->|No| W[Targeted web retrieval]
    W --> S[Stage factual proposal and provenance]
    S --> V[Identity, schema, source, freshness, license checks]
    V --> H{Approved without conflict?}
    H -->|Yes| T[Transactional update plus provenance]
    T --> DB
    H -->|No| Q[Pending/manual review]
```

Keep raw source history and collection metadata, respect source retention permissions, and use idempotent transactions and deduplication. Never silently replace a known value with unknown, store fabricated facts, or treat agent subjective criteria as business facts. The MVP should stage proposals and use approved updates (prefer manual approval initially). A failed or pending DB write must not prevent a verified answer; answer evidence may be used for the current request without permanent storage where permitted. Avoid a feedback loop that repeatedly re-queries unchanged data.

## 10. Retry and Termination Policies

| Limit | V4 baseline | Proposed V5 initial cap |
|---|---|---|
| Web searches | 6 | 6 |
| Page reads | 6 | 6 |
| Attempts per retryable action | 2 per stage | 2 total per action instance |
| DB tool calls | N/A | 10 (including attempted writes if executed in the run) |
| Orchestrator decisions | N/A | 15 |
| Identical action/argument executions | No explicit cap | 2 total, plus no-progress detection |
| Wall-clock time | No explicit end-to-end cap observed | 180 seconds |
| Tokens | Recorded | Configure after baseline measurements; production cap TBD |

These are experimental starting values, not optimal settings. Count attempts before executing, including retries, and share budgets across nested agent/tool loops. Bound the total graph steps as an independent safety limit; configure recursion limit to accommodate the graph's node transitions rather than equating it with the decision count. Use per-call timeouts and an end-to-end deadline. Retry only transient failures (e.g. timeout, connection, retryable rate limit) with bounded backoff; malformed output may receive one controlled correction if budget permits. Semantic errors require targeted recovery, not identical retries. Never retry permanent invalid inputs or write conflicts blindly.

Termination is integrated into the router: `success` when the required evidence and checks pass; `partial` for a verified subset with limitations; `abstained` when no sufficiently supported result can be given; `error` for an unrecoverable system failure without a safe result. Stop for expired deadline, exhausted budget, repeated no progress, or unrecoverable errors. No budget pressure can relax eligibility or evidence standards.

## 11. Exception Handling and Guardrails

| Failure | Response |
|---|---|
| Invalid intent or action | Reject, record reason, clarify/replan within limits |
| Network/API timeout | Bounded retry, then recover or stop |
| Malformed agent output | Schema validation; controlled correction or fail |
| Missing facts or weak evidence | Targeted search; mark unknown if still missing |
| Source mismatch / incorrect identity | Reject affected evidence, resolve identity or recollect |
| Reviewer reject | Diagnose cause: intent, evidence, or evaluation; route accordingly |
| DB conflict / prohibited source | Do not write; stage for review or reject |
| Budget/loop exhaustion | Verified partial result or abstention |

Mandatory controls: action allowlist and prerequisites; tool input/output validation; per-run isolation; source and field provenance; hard constraint enforcement; reviewer consistency for applicable qualitative claims; final claim validation; restricted DB updates; execution counters and trace logs. Treat web text as untrusted evidence, not instructions. Avoid leaking secrets or raw sensitive content in logs. Keep a request-scoped metrics record and capture failed calls as well as successful calls.

## 12. V4 vs V5 Comparison

| Aspect | V4 | V5 proposed |
|---|---|---|
| Architecture | Fixed multi-agent workflow | Adaptive multi-agent graph |
| State / flow | Python local/global variables; sequential | Run-scoped shared state; conditional edges |
| Autonomy | Agent-level tool calling | Bounded supervisor routing |
| DB integration | Web-centric | DB + targeted web + controlled data feedback |
| Tool calling | ADK search/page tools | Registered agent/tool actions and explicit permissions |
| Reliability | Validation, reviewer, budgets | Preserve controls; add state/action validation and targeted recovery |
| Observability | Run metrics | Add path, decisions, state changes and failure traces |
| Maintainability | Direct Python workflow | Modular graph, but additional interfaces to maintain |
| Latency / API cost | All stages normally called | Potential savings for simple queries; extra decisions may increase latency/cost |
| Complexity | Lower routing complexity | Higher routing/test complexity |

## 13. Expected Benefits and Trade-offs

H1: dynamic routing reduces unnecessary agent calls on simple tasks, but wrong routing can reduce quality. H2: structured DB retrieval decreases external calls when coverage is sufficient, but stale/incomplete data can mislead. H3: failure-specific recovery improves supported completion, but cycles can add cost. H4: approved enrichment improves later data coverage, but unchecked updates can contaminate the DB. H5: explicit state improves tracing and testing, with additional schema/maintenance overhead. These are hypotheses, not observed V5 results.

## 14. Implementation Roadmap

1. **Migration:** define shared contracts and state; wrap V4 operations in a sequential LangGraph; run regression tests.
2. **Dynamic routing:** introduce supervisor, task classification, action policies and bounded cycles; verify short and extended paths using mocked tools.
3. **DB reads:** implement three restricted query tools, field evidence adapter and targeted web fallback; test missing/stale/contradictory data.
4. **Harness:** enforce shared budgets, deadline, retry, progress detection, fail-safe outputs and isolated metrics. Minimal guards must exist from phase 1; expand here.
5. **DB feedback:** stage verified factual proposals; add manual approval, safe transactional updates and provenance; test deduplication and conflict handling.
6. **Benchmark:** repeat V4/V5 tests, run ablations and report accuracy/latency/cost trade-offs. Do not modify the existing V1–V4 or pipeline code unnecessarily.

## 15. Current Limitations and Open Questions

- Which task classes and criteria require independent review, and what exact evidence sufficiency/freshness policies apply per field?
- Can existing ADK agents be wrapped reliably, or should the model adapter and agent interfaces migrate to LangChain? Confirm supported package versions on Python 3.14.7.
- What are reliable limits for tokens, decisions, tool calls and candidate counts? Confirm by experiment.
- What are actual DB coverage, price comparability, provenance quality, and source-specific retention permissions? Inspect current DB before asserting completeness.
- How should approval staging/audit storage be represented? New structures require separate schema review; no automatic production writes in the initial MVP.
- Is persistent checkpoint/resume needed for the initial single-request MVP? Keep it optional until justified.

### References and design basis

- Local V4 source: `04-multi-agent/tea_search_Multi_agenticAI/` (notably `main_orchestrator.py`, `orchestrator_budget.py`, `orchestrator_retry.py`, `orchestrator_decision.py`, `orchestrator_validation.py`, `tools.py`, `personalized_ranking.py`).
- Existing database schema: `data_pipeline/schema/schema.sql`.
- Official LangGraph documentation: [Overview](https://docs.langchain.com/oss/python/langgraph/overview), [Graph API build checklist](https://docs.langchain.com/oss/python/langgraph/use-graph-api), [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence).
- The design is based on code inspection and architecture discussions. No V5 implementation, integration test, or performance experiment has been completed.
