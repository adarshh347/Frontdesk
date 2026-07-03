# Frontdesk — Decisions Log

Two lines per decision: **what** we chose and **why**. Doubles as the portfolio writeup.

---

**Hard rule: never write LiveKit APIs from memory.**
Every LiveKit signature is verified against the `livekit-docs` MCP (or live docs) before use — the SDK moves fast and guessing produces code that silently breaks.

**Single domain (dental office) for the golden case.**
Multiple domains would bloat the eval and violate today's scope; the collect→check→confirm *structure* transfers to other receptionist domains without duplicating scenarios.

**Deterministic fake calendar with fixed "today" (Fri Jul 3, 2026) and two pre-booked slots.**
An eval needs a fixed world — hard-coded taken slots make the "no availability" fork reproducible instead of flaky.

**Barge-in included in the spec; soft-yield chosen, but tuning deferred.**
On interrupt the agent finishes its current thought, then handles the change (soft-yield, not hard cut-off) — feels less abrupt on a phone. *How aggressively* to yield is a knob we tune later, not on day one.

**Two agents (Claude + Codex) collaborate via file-based handoff in `.agents/`.**
Neither can see the other's chat; a shared repo file is the only reliable channel, so each writes its state to `.agents/<name>-handoff.md` before handing off.

**FakeCalendar is instantiated per-session on the `Assistant` agent (`self._calendar`), not module-global.**
Module-global would leak bookings across calls and break eval isolation; per-session gives the `book_appointment` tool access AND a fresh calendar per call/test for free.

**Latency instrumentation = subscribe to `conversation_item_added`, read `ChatMessage.metrics`.**
LiveKit pre-computes `e2e_latency` (the sub-800ms target), `llm_node_ttft`, `tts_node_ttfb` per turn — no manual timestamping. Session-level `metrics_collected` is deprecated; don't use it.

**The LLM normalizes "Tuesday at 2" into structured tool args (`day=YYYY-MM-DD`, `time=HH:MM`); Python only validates.**
LLMs are reliable at date/time parsing and it keeps the tool simple; we inject the fixed "today" into the instructions so relative dates resolve against the golden world, not the real clock.

**On a taken slot, offer 2 alternatives by BRACKETING (nearest open before + nearest open after).**
Gives the caller a choice on both sides and matches the golden transcript (taken 2:00 -> offer 1:30 and 3:00); backfill from one side if the other is empty.

**STT locked to English (`language="en"`), not the quickstart default `"multi"`.**
First console run mis-detected Hindi/Russian/Spanish on short audio (name became "Aderse Kumar"); the receptionist is English-only, so monolingual is more accurate and cheaper.

**Known bottleneck after first live run: LLM TTFT ~2s dominates e2e latency (~2.5-3.7s vs 800ms target).**
TTS TTFB was fine (~0.3s); optimization is a later session — instrumentation hooks are in and print e2e/ttft/ttfb per turn.
