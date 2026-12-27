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

Each agent has a scoped instruction, a word limit and a token cap. Its status, length, duration and any error are recorded.

### Framework comparison method

All scores come from the run itself:

| Measure | Weight | Source |
|---|---|---|
| Expected output produced | 20% | Task validation or agent status |
| Concept coverage | 40% | Share of twelve planning concepts found in the generated text, without schema field names |
| Capability score | 40% | Share of six capabilities demonstrated in the run |

Word count is reported but not scored. The highest-ranked framework that produced its output is recommended. The model then writes an evaluation of each framework, but it cannot change the ranking.

## 3. Results

**Pending a live Azure OpenAI run.** Only stubbed test runs have been made so far, and their placeholder output is not a result. This section will present the product discovery report, the finalized product plan, the agent outputs, the framework ranking and the final recommendation.

## 4. Conclusion

### Key insights

Insights about output quality and framework performance depend on the live run. The design itself showed that:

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
