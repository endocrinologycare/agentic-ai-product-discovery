# Project Report: AI Product Discovery and Planning Assistant

## 1. Introduction

**Objective.** Build an assistant that turns a business requirement into a structured product concept, a roadmap and an implementation strategy, and use the work to compare the agentic frameworks involved.

**Problem statement.** Organisations spend significant time analyzing business problems, identifying users, generating product ideas, prioritizing features and preparing proposals. The work is largely manual, and its depth and structure vary between analysts.

**Business relevance.** The requirement comes from technology consulting. It asks for faster product discovery and more consistent planning decisions, from a system that is affordable, easy to understand and suitable for a small product-development team. The notebook uses that requirement, unchanged, as its only input.

## 2. Implementation overview

### Discovery agent (LangChain)

`ProductDiscoveryAgent` validates the requirement, then offers three operations:

- A text chain writes a readable analysis of the problem, users, product idea and features.
- A structured chain turns that analysis into a `ProductDiscoveryReport`. The schema allows one product name, exactly two personas and exactly five uniquely named features, each with a priority. An invalid reply is retried, up to three attempts in total.
- A tool agent lets the model choose among three tools: reading a field of the requirement, ranking features by impact and effort, and checking a feature against the constraints. Tool errors go back to the model and are logged.

### Planning workflow (LangGraph)

Eight nodes share one typed state:

```mermaid
flowchart TD
    A[Analyze requirements] --> B[Prioritize features]
    B --> C[Assess feasibility]
    C --> D[Create roadmap]
    D --> E[Generate proposal]
    E --> F[Review proposal]
    F -->|needs revision, limit not reached| G[Revise proposal]
    G --> F
    F -->|approved, or limit reached| H[Finalize plan]
```

Prioritization is done in code: features are ordered by discovery priority, then by how many clarified requirements share a keyword with them. The other planning nodes use the model with validated schemas.

A proposal is approved when the reviewer chooses to approve it and scores it at least 8 out of 10. Otherwise it is revised, at most twice. A plan that reaches the limit without approval is finalized with that outcome stated and the open feedback attached.

### Multi-agent collaboration (Google ADK and Microsoft-style)

The product analysis and solution design agents run in parallel through ADK runners. The product manager agent then uses both outputs to set decisions and priorities. ADK reaches Azure OpenAI through LiteLLM.

The serial review passes the plan and all three outputs to a product reviewer agent, and then to a final strategy agent that also receives the review. It follows the sequential pattern of Microsoft's agent frameworks in a small class of its own. No Microsoft agent package is used, because the project's package list does not include one.

Each agent has a scoped instruction, a word limit and a token cap. An answer more than 20% over its word limit is sent back to the model to be shortened, up to three times. Status, length, duration, shortening and any error are recorded.

### Framework comparison method

All scores come from the run itself:

| Measure | Weight | Source |
|---|---|---|
| Expected output produced | 20% | Task validation or agent status |
| Concept coverage | 40% | Share of twelve planning concepts found in the generated text, without schema field names |
| Capability score | 40% | Share of six capabilities demonstrated in the run |

Word count is reported but not scored. The highest-ranked framework that produced its output is recommended. The model then writes an evaluation of each framework, but it cannot change the ranking.

## 3. Results

These results come from one live run on Azure OpenAI with the `gpt-5-mini` deployment on 31 December 2026. The full output is in the notebook and in `outputs/live/results.json`.

| Task | Validation checks passed |
|---|---|
| Task 1 | 7 of 7 |
| Task 2 | 9 of 9 |
| Task 3 | 4 of 4 |
| Task 4 | 6 of 6 |

### Product discovery report

**Product:** Discovery Accelerator

A lightweight, opinionated web app that guides small consulting teams through a short, repeatable discovery flow: define problem, capture target users and assumptions, generate and group ideas, prioritize with transparent scoring, and plan quick validation experiments. It auto-compiles findings into a one-page, exportable proposal and records a decision trail. The product emphasizes minimal configuration, default best-practice templates, and integrations with common collaboration tools so teams can adopt it immediately.

**Personas:** Engagement Lead and Product Manager (Consulting)

### Finalized product plan

**Outcome:** Finalized at the revision limit without approval. The last review scored the proposal 8 out of 10 after 2 revisions. Approval needs both a score of at least 8 and a decision to approve.

| Rank | Feature | Priority | Feasibility | Effort | Main risk |
|---|---|---|---|---|---|
| 1 | Guided discovery flow | High | High | Medium | Scope creep and UX complexity—attempting to cover too many discovery approaches will bloat the flow and increase onboarding friction. |
| 2 | Template library | High | High | Small | Over-customization—allowing deep template edits increases setup time and complexity. |
| 3 | Configurable prioritization engine | High | Medium | Medium | Complexity in supporting multiple scoring frameworks and ensuring correct calculations and UX for rationales. |
| 4 | One-page proposal generator | Medium | High | Medium | Export formatting variability across PDF/slide outputs and mapping discovery data to a concise one-page layout. |
| 5 | Decision log & audit trail | Low | Medium | Medium | Potential to expand into full audit/enterprise compliance (versioning, retention, legal-grade logs) which increases complexity and cost. |

| Phase | Timeline | Features |
|---|---|---|
| Phase 1 — Core discovery and templates | Weeks 1–4 | Guided discovery flow; Template library |
| Phase 2 — Prioritization engine | Weeks 5–8 | Configurable prioritization engine |
| Phase 3 — Proposal export and sharing integrations | Weeks 9–12 | One-page proposal generator |
| Phase 4 — Decision log & audit trail | Weeks 13–16 | Decision log & audit trail |

**Feedback still open:**

- Clarify Phase-level acceptance criteria and measurable definitions for Phases 2–4 (e.g., target accuracy/stability for prioritization engine, export success targets, decision-log retention/defaults). Include exact pass/fail thresholds and sample sizes for each phase rather than relying only on Phase 1 pilot numbers.
- Enumerate and lock down the five core templates (names and rough field lists) and specify template editing guardrails (which fields are editable, what reorder/duplication is allowed). This prevents scope creep and ensures export/layout mapping rules are implementable.
- Define exact prioritization behaviors: provide tie-break rules, explicit server-side calculation formulas for each framework (including Reach/time window units for RICE and numeric ranges), and precise snapshot behavior when switching frameworks (what historical scores look like and how they map).
- Expand GDPR/data-retention and redaction spec: define default retention periods, redaction mechanics (soft-delete vs irreversible redaction), export deletion flows, and how immutable decision entries comply with GDPR (e.g., addendum vs redaction).
- Detail OAuth contingency and timeline: acknowledge Google OAuth verification risk and include fallback behavior (copy-link + download-only export, manual Drive connector steps). Specify exact OAuth scopes that will be requested and user consent UX.
- Tighten security and operational details: specify encryption-at-rest key management approach, backup/restore RTO/RPO targets, rate-limiting thresholds per endpoint, logging/PII practices, and whether penetration testing or SSO will be required before GA for paying customers.
- Add more explicit instrumentation schema: list key event fields and required metadata (user_id, workspace_id, timestamps, numeric metric values, rationale_length, export_format, export_latency, error_codes) and a data retention plan for analytics.
- Clarify collaboration model: state whether the workspace supports concurrent multi-user editing, locking, or single-editor sessions. If realtime editing is out of scope, define expected UX (e.g., copy-link invites to collaborate sequentially) to align with constraints on integration depth.

### Agent collaboration

| Workflow | Agent | Status | Words | Limit | Shortened |
|---|---|---|---|---|---|
| Google ADK | product_analysis_agent | completed | 335 | 350 | no |
| Google ADK | solution_design_agent | completed | 410 | 400 | no |
| Google ADK | product_manager_agent | completed | 330 | 300 | no |
| Microsoft-style | product_reviewer_agent | completed | 344 | 300 | no |
| Microsoft-style | final_strategy_agent | completed | 395 | 350 | yes |

The check allows 20% over each limit. The full text of every agent is in the notebook.

### Framework ranking

| Rank | Framework | Concept coverage | Capability score | Overall score |
|---|---|---|---|---|
| 1 | LangGraph | 83.3% | 66.7% | 80.0 |
| 2 | Microsoft-style | 75.0% | 33.3% | 63.3 |
| 3 | LangChain | 66.7% | 33.3% | 60.0 |
| 3 | Google ADK | 83.3% | 16.7% | 60.0 |

**Recommendation:** LangGraph. LangGraph has the highest overall score (80.0), with 83.3% concept coverage and a 66.7% capability score. Best suited for: multi-step processes with branching, loops and limits.

The project implements 9 of the 13 best practices it was checked against. Overall project score: 86.6 / 100.

## 4. Conclusion

### Key insights

The notebook was run live three times while it was being finished. The first two runs failed one Task 3 check because the final strategy agent went over its word limit, which led to the shortening step. The third run is the one reported here. Together they showed that:

- LangGraph ranked first with a score of 80 every time. The order of the other three changed, so only first place is a stable result.
- The reviewer never approved a proposal. The last reviews scored 7, 7 and 8 and still asked for changes, so the revision limit was what ended the loop.
- The model does not keep to a word limit reliably. Counting the words in code and asking again worked better than the instruction alone.

- Schemas make each stage's output safe for the next stage to use, and the exact-count rules are enforced in code.
- Decisions with clear rules, such as routing, ranking and the recommendation, are easier to check in code than in a prompt.

### Limitations

- The four stages do different jobs, so the ranking reflects how each framework was used here. LangGraph's stage had the widest job, which favours it on capabilities.
- Concept coverage looks for keywords. It shows that a topic was mentioned, not that it was handled well.
- The weights, concept list and approval threshold are design choices.
- The reviewer uses the same model as the author, so it may miss the same problems.
- Model output varies between runs.

### Future enhancements

- Human approval before the plan is finalized
- Saved checkpoints so that an interrupted run can resume
- Token and cost tracking
- Output quality measured against a reference set over several runs
