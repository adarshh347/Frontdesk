"""In-memory fake calendar for the Frontdesk agent.

Deterministic on purpose: this is the fixed world our golden transcript
(evals/golden_booking.md) asserts against. No real Google Calendar yet —
that swaps in behind the same small interface later.

Fixed world:
  - "Today" = Friday 2026-07-03.
  - Bookable week: Mon 2026-07-06 .. Fri 2026-07-10.
  - Hours: 09:00-17:00, 30-minute slots (last start 16:30).
  - Pre-booked (unavailable): Tue 2026-07-07 at 14:00 and 14:30.

Times are 24h "HH:MM" strings; dates are ISO "YYYY-MM-DD" strings. Keeping
them as plain strings keeps the tool boundary simple; the LLM tool is
responsible for normalizing caller speech ("Tuesday at 2") into these.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

TODAY = date(2026, 7, 3)
OPEN = time(9, 0)
CLOSE = time(17, 0)
SLOT_MINUTES = 30

# Business days for this fixed week (Mon–Fri).
BOOKABLE_DAYS = [date(2026, 7, 6) + timedelta(days=i) for i in range(5)]

# Slots taken before the call starts — forces the "no availability" fork.
_SEED_BOOKED = {
    ("2026-07-07", "14:00"),
    ("2026-07-07", "14:30"),
}


def _day_slots() -> list[str]:
    """All slot start times in a business day, as 'HH:MM' strings."""
    slots: list[str] = []
    cur = datetime.combine(date.min, OPEN)
    end = datetime.combine(date.min, CLOSE)
    while cur < end:
        slots.append(cur.strftime("%H:%M"))
        cur += timedelta(minutes=SLOT_MINUTES)
    return slots


ALL_SLOTS = _day_slots()  # ["09:00", "09:30", ..., "16:30"]


@dataclass
class Appointment:
    day: str          # "YYYY-MM-DD"
    time: str         # "HH:MM"
    name: str
    reason: str
    phone: str
    new_patient: bool


@dataclass
class FakeCalendar:
    """A tiny booking store. Mechanical only — no product decisions here.

    The *policy* (how many alternatives to offer, how to phrase them) lives in
    the agent's book_appointment tool, not in this store.
    """

    booked: dict[tuple[str, str], Appointment] = field(default_factory=dict)
    _seed: set[tuple[str, str]] = field(default_factory=lambda: set(_SEED_BOOKED))

    def is_valid_slot(self, day: str, slot: str) -> bool:
        """True if day is a bookable business day and slot is a real slot time."""
        try:
            d = date.fromisoformat(day)
        except ValueError:
            return False
        return d in BOOKABLE_DAYS and slot in ALL_SLOTS

    def is_available(self, day: str, slot: str) -> bool:
        """True if the slot is valid and not already taken (seed or booked)."""
        if not self.is_valid_slot(day, slot):
            return False
        key = (day, slot)
        return key not in self._seed and key not in self.booked

    def available_slots(self, day: str) -> list[str]:
        """Open slot times for a given day, in chronological order."""
        return [s for s in ALL_SLOTS if self.is_available(day, s)]

    def book(
        self,
        day: str,
        slot: str,
        *,
        name: str,
        reason: str,
        phone: str,
        new_patient: bool,
    ) -> Appointment:
        """Reserve a slot. Raises ValueError if it isn't available."""
        if not self.is_available(day, slot):
            raise ValueError(f"Slot {day} {slot} is not available")
        appt = Appointment(day, slot, name, reason, phone, new_patient)
        self.booked[(day, slot)] = appt
        return appt
