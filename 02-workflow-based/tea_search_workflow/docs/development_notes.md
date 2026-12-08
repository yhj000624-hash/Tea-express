# Development Notes
English | [한국어](development_notes.ko.md)

## 1. Architectural Motivation

Tea-Express V2 explores a workflow-based alternative to the hybrid architecture implemented in V1.

The main objective was to make execution order, external tool usage, evidence handling, and assessment procedures more explicit and controllable.

The architecture separates LLM-based interpretation from deterministic Python operations.

## 2. Candidate Selection

During development, candidate selection was revised to incorporate initial evidence-based assessments before selecting candidates for further investigation.

The resulting workflow performs initial assessment, fit aggregation, candidate selection, follow-up investigation, reassessment, and final ranking.

This design allows additional research to focus on candidates selected using the available assessment results.

## 3. Evidence Quality and Traceability

Evidence validation was introduced to distinguish between matched, contextual, mismatched, and unconfirmed sources.

The implementation separates place and region identification from individual evidence quotations.

Evidence IDs and source IDs allow Python to restore original quotations and URLs instead of requiring the LLM to reproduce them.

Contextual evidence is restricted to relevant S2 assessment criteria.

## 4. Uncertainty Handling

Assessment status and evidence strength are represented separately.

Insufficient evidence is represented as `unknown` rather than automatically being interpreted as a negative assessment.

Evidence recency is also separated from current availability. A recently published source does not establish that an activity is still available.

## 5. Follow-up Investigation

Additional research targets unresolved assessment criteria.

Criteria with no evidence receive higher priority than criteria with weak evidence.

The workflow validates follow-up plans before execution and limits additional tool requests to three per candidate.

Failed requests are also included in the request count.

## 6. Reassessment and Ranking

After follow-up investigation, the collected evidence is evaluated again.

The workflow recalculates fit scores, updates candidate rankings, and records changes in assessment status and evidence strength.

Previous assessments are retained for comparison.

## 7. Historical Experiments — September 2026

Selected development experiments included:

- Evidence and source ID resolution.
- Mocked follow-up tool execution.
- Evidence quotation extraction.
- Evidence recency checks.
- Recovery from saved intermediate results.
- Offline finalization.
- Manual assessment correction and review.

One quotation extraction experiment produced six quotations instead of one for a selected candidate. The number of supported criteria increased from zero to three.

This was an observed change in assessment output, not a measured improvement in recommendation accuracy.

## 8. Portfolio Preparation — December 2026

The existing implementation was reviewed and tested before publication.

The following changes were made:

- Corrected the indentation of the Tavily extraction counter in `usage_tracker.py`.
- Extended estimated cost reporting to distinguish search and extraction costs.
- Updated two quotation-validation tests to reflect the distinction between individual quote rejection and source-level rejection.
- Added version-pinned dependencies.
- Added an environment-variable template and Git exclusion rules.

The main workflow architecture and ranking implementation were preserved.

All nine existing regression test modules passed in the reviewed environment.

### Validated Environment

- Python 3.14.6
- Google ADK 2.8.0
- Google GenAI 2.22.0
- Tavily Python 0.8.1
- Python-dotenv 1.2.3

The installed environment also passed `pip check`.

## 9. Remaining Limitations

The current implementation has not been evaluated through a controlled comparison against V1.

Recommendation accuracy, LLM output consistency, latency, and comparative API costs remain unverified.

Exact quotation validation establishes that a quotation exists in the collected source, but it does not independently establish that the quotation semantically supports an assessment.

The ranking function uses assessment counts rather than directly weighting evidence strength or recency.

A complete end-to-end rerun using the latest assessment instructions has not been performed during portfolio preparation.
