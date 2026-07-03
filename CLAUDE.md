# Frontdesk — Project Context (for Claude, Codex, and future me)

AI phone receptionist that books appointments. A **cascaded voice agent** on
**LiveKit Agents** (Python). This is a **learning project** as much as a shipping one.

## The one hard rule
**Never write LiveKit APIs from memory.** Verify every LiveKit signature against the
`livekit-docs` MCP (`docs_search`, `code_search`, `get_pages`, `get_python_agent_example`)
or `lk docs` before writing it. The SDK moves fast; guessing produces code that silently
breaks. (This rule already paid off: the current entrypoint uses `AgentServer` +
`@server.rtc_session`, not the older `WorkerOptions`/`entrypoint_fnc` pattern.)

## Working agreement (human = Adarsh)
- **Claude owns plumbing**: scaffolding, deps, glue code, deploy config. Fast, one-line explains.
- **Adarsh owns the load-bearing walls**: the agent loop, tool definitions, turn-detection /
  barge-in config, latency instrumentation, the eval harness. For these: explain the design
  choice FIRST → Adarsh writes/edits → then review. **Pause and check understanding before moving on.**
- Before running any non-trivial block, Adarsh predicts out loud what it does; then we check.
- Keep `DECISIONS.md` current (2 lines/decision — it's also the portfolio writeup).

## Scope (today — keep minimal, do not expand)
- Cascaded pipeline: streaming **STT → LLM → TTS** via **LiveKit Inference** (no per-provider
  keys yet). Built-in **turn detection**.
- **One tool**: `book_appointment`, backed by the fake in-memory calendar. No Google Calendar.
- Testable in the **Agent Console / playground**. **No SIP / phone number yet.**
- Target sub-800ms round-trip is NOT today's goal — just get **latency instrumentation hooks** in.
- Explicitly NOT doing: sub-agents, skills library, multi-language, multiple domains.

## Model pipeline (from LiveKit Inference defaults; revisit later)
- STT: `deepgram/nova-3` · LLM: `openai/chat-latest` · TTS: `cartesia/sonic-3`
- Turn detection: `inference.TurnDetector()` · Noise cancellation: `ai_coustics` plugin

## Layout
```
src/agent.py         # the agent (LOAD-BEARING — Adarsh writes). Run entrypoint.
src/fake_calendar.py # deterministic in-memory calendar (plumbing). Seeded to the golden world.
evals/golden_booking.md  # spec + first eval golden case. Not disposable.
DECISIONS.md         # running decisions log / portfolio writeup.
.agents/             # Claude <-> Codex handoff protocol (see .agents/README.md).
.env.local           # LiveKit creds (gitignored). `lk cloud auth` + `lk app env --write`.
```

## Commands
- Install / sync: `uv sync`
- Talk to the agent in the terminal: `uv run python src/agent.py console`
- Dev mode (connects to LiveKit, use with Agent Console): `uv run python src/agent.py dev`
- Download model files (needed for noise cancellation): `uv run --module livekit.agents download-files`
- Tests / evals: `uv run pytest`

## Env / tooling
Python 3.12.3 · uv 0.11.26 · lk CLI 2.16.7 · livekit-agents 1.6.4
