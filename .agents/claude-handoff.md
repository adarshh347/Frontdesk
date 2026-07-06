# Claude Handoff

_Last updated: 2026-07-07 — Claude (Opus 4.8)_

## Current Goal
Frontdesk: an AI phone receptionist that books appointments, on **LiveKit**.
This is a **learning project** for the human (strong Python, new to LiveKit) — the human
owns the "load-bearing walls," Claude owns plumbing. Read `CLAUDE.md` (not yet created)
and the project brief in the human's first message for the full working agreement.

**Today's scope (minimal, do not expand):**
- Cascaded voice agent: streaming STT → LLM → streaming TTS, using LiveKit **built-in
  turn detection**.
- Use **LiveKit Inference** (not individual Deepgram/Cartesia keys yet) to start.
- **One tool**: `book_appointment`, backed by a FAKE in-memory calendar (no Google Cal yet).
- Testable in LiveKit console/playground. **No SIP / phone number yet.**
- Sub-800ms is NOT a today goal — just get latency instrumentation hooks in place.

## Hard Rules
- **NEVER write LiveKit APIs from memory.** Verify every signature via the `livekit-docs`
  MCP server (tools: `docs_search`, `code_search`, `get_python_agent_example`, etc.).
- Load-bearing files (agent loop, tool defs, turn-detection/barge-in, latency hooks, eval
  harness) are written/edited by the HUMAN with agent review. Do not just write them.

## State / Done so far
- Env verified: Python 3.12.3, uv 0.11.26, lk CLI 2.16.7, **livekit-agents 1.6.4**.
- `livekit-docs` MCP is live in Claude's session.
- `evals/golden_booking.md` — golden transcript (spec + eval case #1), human-APPROVED:
  Fork 1 = exactly 2 alternatives; Fork 2 = soft-yield (finish thought, then handle change).
- `DECISIONS.md` — running decisions log.
- **SCAFFOLD DONE** (plumbing, Claude): `pyproject.toml` (mirrors LiveKit starter deps),
  `.env.example`, `.gitignore`, `CLAUDE.md`. `uv sync` succeeded.
- `src/fake_calendar.py` — deterministic in-memory calendar, seeded to the golden world
  (Mon–Fri Jul 6–10 2026, 09:00–16:30 in 30-min slots, Tue 14:00 & 14:30 pre-booked).
  Smoke-tested: availability, weekend-invalid, book, double-book-blocked all pass.
- **`src/agent.py` WRITTEN by Claude** (plan changed: human now wants Claude to write, but must
  understand every line, walls especially). Imports verified against livekit-agents 1.6.4
  (`import agent` succeeds). Contains all 4 walls: instructions (fixed "today"=Jul 3 baked in),
  `book_appointment` @function_tool on Assistant, AgentSession Inference pipeline +
  TurnDetector, latency hook via `conversation_item_added`+`ChatMessage.metrics`.
  `_nearest_open` bracketing verified to match golden fork-1 (taken 2:00 -> 1:30 & 3:00).
- **RUNS & CONNECTS.** `.env.local` populated (Claude wrote it — human's editor kept saving an
  empty `.env`; both gitignored). `download-files` done (ai_coustics 0.3.0). `python src/agent.py
  dev` registered worker "frontdesk" against wss://frontdesk-40uc5qyg.livekit.cloud (India West),
  plugins loaded — full plumbing chain verified without a mic. Worker then stopped.
- **FIRST LIVE CONSOLE RUN DONE** — agent booked end-to-end (BOOKED 2026-07-09 09:00),
  deflected a medical question, refused an out-of-window date. Full loop works.
- Fix from that run: STT `language="multi"` -> `"en"` (multi mis-detected Hindi/Russian on
  short audio). Latency observed: ttft ~2s (LLM bottleneck), ttfb ~0.3s, e2e ~2.5-3.7s.
- **EVAL HARNESS DONE** — `evals/test_golden_booking.py` (LiveKit text testing framework).
  3 tests pass (main path, fork-1 alternatives, medical deflection), fork-2 barge-in skipped
  with reason (not text-testable). Asserts on calendar state (deterministic) + LLM judge.
  Uses `openai/gpt-4o-mini` (framework forces temp=0; chat-latest rejects it). pyproject gains
  `pythonpath=["src"]` + `testpaths=["evals"]`. Run: `uv run pytest` (~15s, 2 clean passes).
- **LATENCY: LLM swapped chat-latest -> google/gemma-4-31b-it.** Benchmarked TTFT 0.59s vs
  2.36s (4x). agent.py has single-source `LLM_MODEL` const; evals import it (test what ships),
  judge fixed at gpt-4o-mini. All evals pass under Gemma (2x). Benchmark script lives in
  scratchpad (bench_llm.py), not yet in repo.
- **ENDPOINTING tuned**: agent.py sets `turn_handling` endpointing `min_delay=0.3, max_delay=2.0`
  (fixed), down from the audio-detector default 2.5 max — trims the uncertain-turn tail.
  Config schema validated by constructing AgentSession; import clean. NOT feel-tested yet.
- Human to confirm in `console`: warm LLM ttft ~0.6s (Gemma), and uncertain-turn e2e tail
  now caps ~2.0s instead of 2.5s. Endpointing is feel-based, not measurable in text evals.
- **DEPLOYED + TELEPHONY LIVE** (2026-07-04, Claude). `lk agent create --region ap-south`
  built the image (models baked via `download-files`) and deployed agent `CA_JJYSG8WSY34w`
  (Status Running, 1/1 replica). ZERO secrets shipped (Inference + Cloud-injected LIVEKIT_*;
  passed an empty `--secrets-file` to clear non-interactive "multiple env files" error).
  `livekit.toml`, `Dockerfile`, `.dockerignore` committed. Telephony: rented free US number
  `+14159085029` (PN_PPN_mmqJUUGfqgsK, $0 Build plan) + catch-all individual dispatch rule
  `SDR_d25V3627SbFg` ("Frontdesk inbound", `roomConfig.agents=[frontdesk]`, room
  `call-_<caller>_<random>`). Catch-all can't be pinned to a number, so number's rule column
  shows `-` but the `<any>`-trunk rule routes it. `dispatch-rule.json` committed. NOT yet
  test-called (India->US = international; Agent Console tests the agent but bypasses SIP).
- **BYO PROVIDER KEYS (2026-07-04, Claude).** Free LiveKit Inference credits (~$2.50) ran
  out mid voice-testing (`inference_quota_exceeded`, shared STT+LLM+TTS pool). Moved Layer 3
  off Inference: `deepgram.STT("nova-3")` + `groq.LLM("llama-3.3-70b-versatile")` +
  `deepgram.TTS("aura-2-asteria-en")`, keyed by DEEPGRAM_API_KEY/GROQ_API_KEY (in .env.local,
  gitignored; slots documented in .env.example). Added livekit-plugins-deepgram + -groq.
  TurnDetector + adaptive interruption LEFT on Inference — they self-heal to local/VAD.
  Verified: headless tool smoke test + live console both book end-to-end; Groq ttft ~0.25s.
  Watch-outs seen live: Groq free tier = 12k TPM (long calls 429/retry; booking still lands);
  8b-instant or Groq Dev tier are levers. Cloud redeploy uses the two keys as Cloud secrets.
- **STAGE 1 STEP 0 GREEN** (2026-07-07, Claude). Reconciled the `src/agent.py` working-tree
  regression by restoring HEAD (`git checkout -- src/agent.py`) — the editor-ghost had reverted
  it to the pre-BYO `inference.*` pipeline (would 429 + broke eval import). Verified via
  livekit-docs that `RunContext` on `@function_tool` is OPTIONAL in 1.6.4; discarded the stray
  `context:` param. Then ported the eval harness OFF Inference: agent + judge both `groq.LLM`
  (judge = fixed literal `llama-3.3-70b-versatile`). Driving the real shipped model surfaced
  that 70b emits a warm preamble BEFORE the tool call, so the tests now advance past the
  `function_call` + output to judge the confirmation (canonical LiveKit pattern; golden `.md`
  untouched). `uv run pytest` = **3 pass / 1 skip, no 429s** (one transient retryable
  `APIConnectionError` under back-to-back load — single-key 12k-TPM pressure; rerun clean).
  All logged in DECISIONS.md. Working tree: `src/agent.py` clean; `evals/test_golden_booking.py`
  MODIFIED (uncommitted) — Adarsh to commit or Claude on request.
- **NEXT: Stage 1 STEP 1 (Track A / MERGE 1)** — prove the live telephony path (no PSTN call has
  ever reached the agent). Order per `build-plan/stage-1-EXECUTION.md`: A0 ensure the DEPLOYED
  agent has the BYO keys (or run locally in `dev` for live logs on the first call) → A1 re-verify
  dispatch rule `SDR_d25V3627SbFg` → A2 place ONE real inbound call (Option 1: VoIP/softphone to
  `+14159085029`, chosen by Adarsh) → A3 full booking over the phone + clean hangup + recording.
  **Gate: Adarsh must OK spending phone minutes before any live/dev run — Tier-1 only until then.**
- Older backlog: promote bench_llm.py into repo (portfolio); Real Google Calendar arc (Stage 2,
  swaps FakeCalendar behind its interface) — do NOT start until Stage 1 exits.

## Decisions (see DECISIONS.md for full list)
- Single domain (dental office) for the golden case.
- Deterministic fake calendar, fixed "today" = Fri Jul 3 2026, Tue 2:00 & 2:30 PM taken.
- LiveKit Inference first; individual plugins later.

## Open Questions / Blockers
- LiveKit Cloud dev key not yet created (human to run `lk cloud auth`, then
  `lk app env --write --destination .env.local`). BLOCKS running in `dev`/playground;
  does NOT block writing agent.py or `console` mode design discussion.
- Git initialized; first commit a485367 on `master` (15 files, secrets excluded & verified).
  `git diff` is now a second coordination channel between Claude and Codex.

## Ownership (avoid simultaneous edits!)
- `evals/golden_booking.md` — stable, human-approved. Coordinate before edits.
- `DECISIONS.md`, `CLAUDE.md`, `.agents/claude-handoff.md`, `pyproject.toml`, `.env.example`,
  `.gitignore`, `src/fake_calendar.py` — Claude authored (plumbing). Safe to read.
- `src/agent.py` — will be HUMAN-owned (load-bearing). Codex: please don't author it.

## Next planned step
Human returns → Claude explains the entrypoint design (AgentServer / rtc_session /
AgentSession pipeline / where latency hooks & the book_appointment tool attach), human
predicts-out-loud, then HUMAN writes `src/agent.py`. Claude reviews. Do NOT pre-write it.

## Commands Run
- env check; `claude mcp list`
- `uv sync` (ok), `uv pip show livekit-agents` -> 1.6.4
- smoke-tested src/fake_calendar.py (all golden-world assertions pass)
