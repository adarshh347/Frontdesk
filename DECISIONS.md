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

**Eval harness = LiveKit's text-only testing framework (no mic), asserting on TWO surfaces.**
Deterministic calendar state (`agent._calendar.booked` — the real outcome) for "what happened", plus LLM `judge()` for "how it behaved"; drives the real agent + real fake calendar via `session.run()`.

**Evals run under `openai/gpt-4o-mini`, not the production `chat-latest`.**
The framework forces `temperature=0` for determinism (run_result.py + judge.py), which `chat-latest` rejects; gpt-4o-mini is temp-0-capable and matches LiveKit's own example. Trade-off: prompt/tool logic tested, not the exact prod model.

**Fork 2 (barge-in) is NOT covered by the text eval — skipped with a reason, not faked.**
Barge-in is audio timing (interrupting a half-spoken sentence); the text harness is turn-by-turn. Belongs to console/manual + future audio E2E tools.

**Production LLM swapped `openai/chat-latest` -> `google/gemma-4-31b-it` after benchmarking.**
Measured TTFT 0.59s vs 2.36s (4x faster; LLM is ~75% of e2e) and it's LiveKit's latency-optimized default; all evals still pass under Gemma, so 4x speed at no behavioral cost.

**`LLM_MODEL` is a single source of truth in agent.py; evals import it so they test what ships.**
Judge stays on a fixed model (gpt-4o-mini) so the grader doesn't move when the graded model changes.

**Endpointing `max_delay` lowered 2.5s -> 2.0s (fixed mode, min_delay 0.3) to trim the turn-detection tail.**
On uncertain turns the detector waited its full 2.5s max (a 4.2s-e2e turn); 2.0s is a conservative trim that still lets callers pause on phone numbers/dates. Feel-based — not measurable offline, tune in console.

**Deployed to LiveKit Cloud via `lk agent create` (region `ap-south`, immutable); shipped ZERO secrets.**
Because we use LiveKit Inference (no per-provider keys) and the Cloud injects `LIVEKIT_*` at runtime, the agent's secret set is empty — we passed an empty `--secrets-file` to satisfy non-interactive mode. `ap-south` (Mumbai) minimizes latency for our own Agent-Console testing from India; region can't change without delete+recreate. `download-files` runs in the Dockerfile so models are baked into the image (fast cold start). `livekit.toml` (agent id `CA_JJYSG8WSY34w`) is committed as the deployment's identity.

**Pipeline moved OFF LiveKit Inference to bring-your-own provider keys after the free Inference credits (~$2.50) were exhausted.**
Live console/cloud tests 429'd with `inference_quota_exceeded` (shared STT+LLM+TTS credit pool: TTS drains it first, then LLM). Swapped Layer 3 to Deepgram `nova-3` STT + Groq `llama-3.3-70b-versatile` LLM + Deepgram `aura-2-asteria-en` TTS, keyed by `DEEPGRAM_API_KEY`/`GROQ_API_KEY`. LiveKit still owns transport, orchestration, and turn detection — only the model suppliers changed. Verified: headless tool-call smoke test books correctly; live console books end-to-end with Groq ttft ~0.25s.

**Turn detection + adaptive interruption LEFT on LiveKit Inference on purpose — they self-heal to local/VAD when their (separate) free allowance runs out.**
`inference.TurnDetector()` is free on Cloud and auto-falls back to a local CPU model (`v1-mini`); adaptive interruption falls back to VAD. Both degrade gracefully rather than breaking the call, so no code change was needed for them when we dropped Inference for the models. (Observed both fall back cleanly in the live console run.)

**Telephony = LiveKit Phone Number + a CATCH-ALL individual dispatch rule that explicitly dispatches the named agent.**
Rented the 1 free US number (`+14159085029`, $0 on Build plan). A *named* agent (`agent_name="frontdesk"`) is NOT auto-dispatched, so the dispatch rule MUST carry `roomConfig.agents=[frontdesk]` or callers hit a silent room. Rule is catch-all (no `trunk_ids`) so it matches the number without being pinned to it — LiveKit rejects pinning a catch-all to a specific number. Individual rule = one fresh `call-` room per caller, mirroring our per-session `FakeCalendar` isolation. Known demo caveat: instructions freeze "today" to Jul 3 2026, so live calls book into the fixed fake world.
