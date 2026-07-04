"""Frontdesk — an AI phone receptionist that books appointments.

Cascaded voice pipeline (STT -> LLM -> TTS) on LiveKit Agents, using LiveKit
Inference so we don't juggle per-provider keys yet.

Run it:
    uv run python src/agent.py console   # talk in your terminal
    uv run python src/agent.py dev       # connect to LiveKit + Agent Console

Every LiveKit API in this file was verified against the livekit-docs MCP, not
written from memory (see CLAUDE.md, "the one hard rule").
"""

from __future__ import annotations

import logging

from dotenv import load_dotenv

from livekit import agents
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    ConversationItemAddedEvent,
    TurnHandlingOptions,
    function_tool,
    inference,
    room_io,
)
from livekit.agents.llm import ChatMessage
from livekit.plugins import ai_coustics, deepgram, groq

from fake_calendar import ALL_SLOTS, FakeCalendar

load_dotenv(".env.local")

logger = logging.getLogger("frontdesk")

# The LLM, now served by Groq (bring-your-own key) instead of LiveKit Inference — the
# free Inference credits ran out, and Groq is a fast, generous free tier. Groq's LPU
# inference keeps time-to-first-token low, which is ~75% of e2e latency. Single source
# of truth so evals can test what ships.
LLM_MODEL = "llama-3.3-70b-versatile"


# ---------------------------------------------------------------------------
# WALL 1 — the agent persona + booking script (instructions)
# ---------------------------------------------------------------------------
# The fixed "today" is baked in on purpose: the LLM resolves "Tuesday" against
# THIS date, matching the deterministic world in evals/golden_booking.md.
INSTRUCTIONS = """You are the front desk receptionist for Bayside Dental, a dental office.
You answer the phone and book appointments. You are warm, concise, and natural.
Speak in plain spoken sentences with no formatting, symbols, lists, or emojis.

Today is Friday, July 3, 2026. The office is open Monday to Friday, 9 AM to 5 PM,
in 30-minute slots. You can only book appointments for the week of Monday July 6
through Friday July 10, 2026.

To book, collect these from the caller, one or two at a time, conversationally:
- their name
- whether they are a new or returning patient
- the reason for the visit (for example a cleaning, a checkup, a toothache)
- the day and time they want
- a callback phone number

Once you have all of that, call the book_appointment tool. Convert the caller's
spoken day and time into a date like 2026-07-07 and a 24-hour time like 14:00
before calling the tool. If the tool says the slot is unavailable, it will give
you up to two nearby open times. Offer those to the caller, then book the one
they choose. When a booking succeeds, read back the day, time, and service to
confirm, then ask if there is anything else and end the call politely.

You only handle appointment booking. If asked about medical questions, test
results, billing, or anything clinical, say you can't help with that but you can
book a visit with the dentist."""


class Assistant(Agent):
    def __init__(self) -> None:
        # WALL: per-session state. A fresh calendar per Assistant instance means
        # every call (and every eval) is isolated. See DECISIONS.md.
        self._calendar = FakeCalendar()
        super().__init__(instructions=INSTRUCTIONS)

    # -----------------------------------------------------------------------
    # WALL 2 — the one tool. Docstring + arg docs ARE what the LLM reads to
    # decide when and how to call it, so they are written for the model.
    # -----------------------------------------------------------------------
    @function_tool()
    async def book_appointment(
        self,
        day: str,
        time: str,
        name: str,
        reason: str,
        phone: str,
        new_patient: bool,
    ) -> dict:
        """Book a dental appointment in the calendar.

        Args:
            day: The appointment date as YYYY-MM-DD, for example 2026-07-07.
            time: The start time in 24-hour HH:MM, for example 14:00 for 2 PM.
            name: The caller's full name.
            reason: The reason for the visit, for example a cleaning.
            phone: A callback phone number for the confirmation.
            new_patient: True if this is a new patient, False if returning.
        """
        cal = self._calendar

        if not cal.is_valid_slot(day, time):
            return {
                "status": "invalid",
                "message": (
                    "That is not a bookable slot. The office books Monday to "
                    "Friday, July 6 to 10, 2026, 9 AM to 5 PM, on the half hour."
                ),
            }

        if not cal.is_available(day, time):
            alternatives = _nearest_open(cal, day, time, n=2)
            return {"status": "unavailable", "alternatives": alternatives}

        appt = cal.book(
            day, time,
            name=name, reason=reason, phone=phone, new_patient=new_patient,
        )
        logger.info("BOOKED %s %s for %s (%s)", appt.day, appt.time, appt.name, appt.reason)
        return {
            "status": "booked",
            "day": appt.day,
            "time": appt.time,
            "name": appt.name,
            "reason": appt.reason,
        }


def _nearest_open(cal: FakeCalendar, day: str, time: str, n: int = 2) -> list[str]:
    """Up to `n` open slots on `day` to offer when the request is taken.

    Policy (from the golden transcript): BRACKET the requested time — offer the
    closest open slot before it and the closest open slot after it, so the caller
    gets a choice on both sides. If one side is empty, backfill from the other.
    For a taken 14:00 with 14:30 also taken, this yields 13:30 and 15:00.
    """
    open_slots = cal.available_slots(day)  # chronological
    if time not in ALL_SLOTS or not open_slots:
        return open_slots[:n]
    want = ALL_SLOTS.index(time)
    earlier = [s for s in open_slots if ALL_SLOTS.index(s) < want]
    later = [s for s in open_slots if ALL_SLOTS.index(s) > want]

    picks: list[str] = []
    if earlier:
        picks.append(earlier[-1])  # closest slot before the request
    if later:
        picks.append(later[0])     # closest slot after the request

    # If only one side had openings, backfill with the next-closest remaining.
    remaining = [s for s in open_slots if s not in picks]
    remaining.sort(key=lambda s: abs(ALL_SLOTS.index(s) - want))
    picks += remaining[: n - len(picks)]
    return sorted(picks)


# ---------------------------------------------------------------------------
# Entrypoint (boilerplate — the current AgentServer / rtc_session pattern)
# ---------------------------------------------------------------------------
server = AgentServer()


@server.rtc_session(agent_name="frontdesk")
async def entry(ctx: agents.JobContext) -> None:
    session = AgentSession(
        # WALL 3 — the pipeline. Bring-your-own provider keys (Deepgram + Groq) instead
        # of LiveKit Inference, after the free Inference credits ran out. LiveKit still
        # owns transport + orchestration + turn detection; only the model suppliers change.
        stt=deepgram.STT(model="nova-3", language="en"),
        llm=groq.LLM(model=LLM_MODEL),
        # Deepgram Aura-2, voice "asteria" (warm, professional female).
        tts=deepgram.TTS(model="aura-2-asteria-en"),
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(),
            # Cap the "unsure the caller is done" wait. With the audio turn detector,
            # min_delay/max_delay bracket the model's decision: confident -> min (0.3s),
            # unsure -> up to max. Default max is 2.5s (that was our 4.2s-turn tail); 2.0s
            # trims it while still giving callers a beat to pause mid phone-number/date.
            endpointing={
                "mode": "fixed",
                "min_delay": 0.3,
                "max_delay": 2.0,
            },
        ),
    )

    # WALL 4 — latency instrumentation. LiveKit pre-computes the deltas per turn
    # and hands them to us on each ChatMessage. We just read and log them.
    def _on_item(ev: ConversationItemAddedEvent) -> None:
        if not isinstance(ev.item, ChatMessage) or ev.item.role != "assistant":
            return
        m = ev.item.metrics
        logger.info(
            "latency e2e=%s ttft=%s ttfb=%s",
            _fmt(m.get("e2e_latency")),
            _fmt(m.get("llm_node_ttft")),
            _fmt(m.get("tts_node_ttfb")),
        )

    session.on("conversation_item_added", _on_item)

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=ai_coustics.audio_enhancement(
                    model=ai_coustics.EnhancerModel.QUAIL_VF_S
                ),
            ),
        ),
    )

    # Our explicit turn-1 trigger: without this the agent waits silently.
    await session.generate_reply(
        instructions="Greet the caller as Bayside Dental and offer to help book an appointment."
    )


def _fmt(v: float | None) -> str:
    return f"{v:.3f}s" if isinstance(v, (int, float)) else "n/a"


if __name__ == "__main__":
    agents.cli.run_app(server)
