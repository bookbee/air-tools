# air-tools

Read-only capability calls and domain agents for the AIR platform.

> **Status: Phase-0 skeleton.** Structure, config, auth, health/ready/capabilities,
> and one example agent (`order-tracking`) are real; its data lookup is a
> `NotImplementedError` stub — no ecommerce data source exists in this workspace
> yet. See [`docs/00-plan.md`](docs/00-plan.md).

## Where it sits

`air-platform` decomposes a turn into sub-tasks (docs/00-plan.md §4 Q1 in
`air-platform`, resolved as LLM-based decomposition) and sends one coarse
request per sub-task here. Each agent does its own **reason → tool call →
interpret** loop internally, against real data, and returns one structured
result — air-platform never sees the intermediate reasoning, only the
request/response pair.

```text
air-platform  ──POST /v1/agents/{name}──▶  air-tools  ──chat──▶  air-llm
                                               │
                                               └──tool call──▶  (a real data
                                                                  source, not
                                                                  built yet)
```

This placement — agent reasoning *inside* air-tools rather than inside
air-platform — was decided against `shopassist-service`
(`~/git/iisc-genai/shopassist-service`), whose five agents
(`OrderTrackingAgent` et al.) proved the reason → tool → interpret shape
working, in one process. Splitting it out, each agent needs its own air-llm
client; that's what `clients/llm.py` is for.

**Read-only, structurally.** No route or client method in this service
mutates anything. An agent that decides a mutation is warranted returns
`needs_confirmation=True` and stops (`schemas/agents.py`) — air-platform is
the one that talks to `air-action`'s propose/confirm path. shopassist's own
retrospective names skipping exactly this check (`cancel_order`/`delete_order`
with no ownership or confirmation gate) as its highest-severity gap; this
service is built so that gap can't recur here.

## Quickstart

```bash
make dev            # .venv + toolchain
make env            # .env from .env.example, if absent
make run            # http://127.0.0.1:8084

curl -s localhost:8084/v1/health

curl -s -X POST localhost:8084/v1/agents/order-tracking \
  -H 'X-API-Key: airt_local_dev_key' -H 'Content-Type: application/json' \
  -d '{"task":"where is my order","user_id":"cust-1"}'
```

**air-llm is required.** Without it `/v1/ready` is a 503 naming it as the
cause — no agent can reason without a model. The service still boots and
serves `/v1/health` regardless.

```bash
cd ../air-llm && make up
```

`make check` runs ruff, mypy (strict) and the tests.

## Adding an agent

1. Implement the `Agent` protocol (`agents/base.py`) in a new module under
   `agents/` — `agents/order_tracking.py` is the shape to copy.
2. Wire a real tool call: a data source's client, not a stub.
3. Add the name to `AgentName` (`constants.py`) and to `AppState`/`main.py`'s
   construction.
4. Add the branch in `api/v1/agents.py`'s `run_agent` and to `/v1/capabilities`'
   agent list.

No air-platform release is needed — it discovers agents through
`/v1/capabilities` at runtime.
