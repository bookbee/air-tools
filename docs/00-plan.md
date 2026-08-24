# air-tools — Plan

**Status:** Phase-0 skeleton · **Owner:** Vikas Roy
**Source:** Decided alongside `air-platform`'s open design questions
(`air-platform/docs/00-plan.md` §4), against `shopassist-service`
(`~/git/iisc-genai/shopassist-service`) and an enterprise reference diagram.

## 1. Problem statement

`air-platform` orchestrates a conversation but owns no domain expertise of its
own (its own non-goals: "No tool implementations... the work lives in
air-tools and air-action"). Something has to hold the read-only, per-domain
logic — order tracking, product recommendation, and whatever comes after —
each of which needs its own reasoning (an LLM call to decide what to look up
and how to phrase the result), not just a flat data-access call.

`shopassist-service` proved this shape working, in one process: five agents,
each doing **reason → tool call → interpret**. air-tools is that shape,
externalised — one agent per domain, each with its own air-llm client, called
by air-platform through one coarse request per sub-task.

## 2. Goals

| # | Goal | Acceptance signal |
| --- | --- | --- |
| G1 | One request per sub-task | air-platform sends `AgentRequest`, gets `AgentResult` — no intermediate reasoning crosses the boundary |
| G2 | Structurally read-only | No route or client in this repo can mutate anything, ever |
| G3 | New agent, no air-platform release | `/v1/capabilities` is the actual inventory; adding an agent is a deploy here alone |
| G4 | All model traffic through air-llm | No provider SDK, no provider key in this repo |
| G5 | Mutation proposals, never executions | An agent that finds a mutation warranted returns `needs_confirmation=True` and stops |

## 3. Non-goals (v1)

- **No mutations.** Not even a "propose" call to air-action from here —
  air-platform is the one that routes a `needs_confirmation` result onward.
- **No model hosting.** air-llm is the only model path.
- **No retrieval/indexing.** That's air-rag's; an agent that needs a RAG
  lookup calls air-rag, the same way air-platform's GATHER step does.
- **No session/conversation state.** Each call is one sub-task; conversation
  history assembly is air-platform's job.

## 4. Decisions taken

| Decision | Choice | Rationale |
| --- | --- | --- |
| Agent placement | Inside air-tools, not air-platform | Confirmed with the user against the diagram/shopassist review: keeps a new agent addable without an air-platform release |
| Routing to this service | air-platform's planner, LLM-based decomposition | air-platform's own Q1 resolution; this repo doesn't participate in that decision, only receives its output |
| Per-role LLM aliases | `agent_reason`, `agent_interpret` (air-llm `routing.yaml`) | Realises the enterprise diagram's per-role fine-tuned endpoints without a new service |
| Auth | `X-API-Key`, salted-sha256, scopes — no channel concept | This service has one caller shape (another AIR service, or an operator), unlike air-platform's customer/business split |
| Language / runtime | Python 3.12, FastAPI, Pydantic v2 | Matches every other AIR service |
| Port | **8084** | air-infra/README.md's port map |

## 5. Phased delivery

### Phase 0 — Skeleton (this)

`pyproject.toml`, Makefile, Dockerfile, compose, config, app factory,
structured logging, RFC 9457 errors, API-key auth, `/v1/health` + `/v1/ready`
+ `/v1/capabilities`, the `Agent` protocol, one example agent
(`order-tracking`) with a stubbed tool call.

### Phase 1 — A real agent

Wire `order-tracking`'s tool call against a real data source. Add a second
agent (product recommendation is the natural next one, since air-rag exists
to back it).

### Phase 2 — Hardening

Per-agent rate limits and cost ceilings, circuit breaker on air-llm calls,
OTel tracing spanning the reason/tool/interpret sequence.

Full HLD/LLD are deferred until Phase 1 has a real agent to design against —
the same order air-platform itself followed.
