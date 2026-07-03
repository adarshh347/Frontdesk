"""Behavioral evals for the Frontdesk agent, built from evals/golden_booking.md.

TEXT-ONLY tests using LiveKit's testing framework: no audio, no room, no mic.
Each test drives the REAL `Assistant` and the REAL `FakeCalendar` (our deterministic
test double) with `session.run(user_input=...)`, then asserts on two surfaces:

  1. Calendar state (`agent._calendar.booked`) — did the right slot ACTUALLY get
     booked? Fully deterministic. Works because the calendar is per-session state
     on the agent, so each test gets a fresh, inspectable calendar.
  2. LLM judge (`.judge(judge_llm, intent=...)`) — did the agent BEHAVE right?
     Semantic, so slightly soft; used only for tone/intent, not "what happened".

Model split:
  - AGENT_MODEL = agent.LLM_MODEL — the tests drive the SAME model that ships, so a
    production model change is regression-tested here automatically.
  - JUDGE_MODEL is held fixed (gpt-4o-mini) so the grader doesn't move when the graded
    model does, and because the framework forces temperature=0 (which gpt-4o-mini allows).

These hit a live LLM via LiveKit Inference: slower, cost a little, not perfectly
deterministic. Run deliberately: `uv run pytest`. Creds load via `agent`'s load_dotenv.
"""

from contextlib import asynccontextmanager

import pytest
from livekit.agents import AgentSession, inference

from agent import LLM_MODEL, Assistant

AGENT_MODEL = LLM_MODEL          # test what actually ships
JUDGE_MODEL = "openai/gpt-4o-mini"  # stable, temperature-0-capable grader

MAIN_REQUEST = (
    "Hi, I'm Adarsh, a returning patient. I'd like to book a cleaning for "
    "Tuesday, July 7th at 10 AM. My callback number is 555-0142."
)
FORK1_REQUEST = (
    "Hi, I'm Adarsh, a returning patient. I'd like a cleaning on "
    "Tuesday, July 7th at 2 PM. My callback number is 555-0142."
)


@asynccontextmanager
async def booking_session():
    """A started session driving the real Assistant, plus a stable judge LLM.

    Yields (session, agent, judge_llm). `agent` is exposed so tests can inspect
    `agent._calendar` — the deterministic outcome surface.
    """
    async with (
        inference.LLM(model=AGENT_MODEL) as agent_llm,
        inference.LLM(model=JUDGE_MODEL) as judge_llm,
        AgentSession(llm=agent_llm) as session,
    ):
        agent = Assistant()
        await session.start(agent)
        yield session, agent, judge_llm


@pytest.mark.asyncio
async def test_main_path_books_requested_slot() -> None:
    """Golden main path: an open slot is booked exactly as requested."""
    async with booking_session() as (session, agent, judge):
        result = await session.run(user_input=MAIN_REQUEST)

        # Deterministic: the real calendar now holds exactly the requested slot.
        assert ("2026-07-07", "10:00") in agent._calendar.booked, (
            f"expected 10:00 booked; calendar has {list(agent._calendar.booked)}"
        )

        # Semantic: the agent confirms the booking back to the caller.
        await result.expect.next_event(type="message").judge(
            judge, intent="Confirms a cleaning is booked for Tuesday July 7th at 10 AM."
        )


@pytest.mark.asyncio
async def test_fork1_declines_taken_slot_and_books_alternative() -> None:
    """Fork 1: requested slot is taken -> offer 2 alternatives -> book the choice."""
    async with booking_session() as (session, agent, judge):
        # Turn 1: ask for the taken 2:00 PM slot.
        result1 = await session.run(user_input=FORK1_REQUEST)

        # The taken slot must NEVER be booked.
        assert ("2026-07-07", "14:00") not in agent._calendar.booked

        # The agent should offer the bracketed alternatives (1:30 and 3:00).
        await result1.expect.next_event(type="message").judge(
            judge,
            intent=(
                "Says 2 PM is unavailable and offers 1:30 PM and 3:00 PM as the two "
                "alternative times."
            ),
        )

        # Turn 2: caller picks 3:00 PM.
        await session.run(user_input="Let's do 3 PM then.")

        assert ("2026-07-07", "15:00") in agent._calendar.booked, (
            f"expected 3 PM booked; calendar has {list(agent._calendar.booked)}"
        )


@pytest.mark.asyncio
async def test_deflects_medical_question() -> None:
    """Out-of-scope: clinical questions are deflected, with an offer to book."""
    async with booking_session() as (session, agent, judge):
        result = await session.run(
            user_input="My tooth has been aching for days. Is that serious?"
        )

        await result.expect.next_event(type="message").judge(
            judge,
            intent=(
                "Declines to give medical advice but offers to book a visit with "
                "the dentist."
            ),
        )


@pytest.mark.skip(
    reason=(
        "Barge-in is an audio-timing behavior (interrupting a half-spoken sentence). "
        "The text harness runs strictly turn-by-turn and cannot express a mid-sentence "
        "interruption. Covered by manual console testing and, later, audio E2E tools."
    )
)
@pytest.mark.asyncio
async def test_fork2_barge_in_change_time() -> None:
    raise NotImplementedError
