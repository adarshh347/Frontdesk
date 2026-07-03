# Golden Transcript — Booking Call (Spec + Eval Case #1)

This is the **spec** for the Frontdesk voice agent AND our **first eval golden case**.
It is not disposable. When behavior changes, we change this file deliberately.

Domain: **dental office** ("Bayside Dental"). Single domain on purpose — see DECISIONS.md.

---

## Fixed world (so the eval is deterministic)

- "Today" for the agent = **Friday, July 3, 2026**.
- Hours: **Mon–Fri, 9:00 AM – 5:00 PM**, **30-minute** slots.
- Fake in-memory calendar, week of **Mon Jul 6 – Fri Jul 10, 2026**.
- **Pre-booked / unavailable slots:**
  - Tue Jul 7 — **2:00 PM**, **2:30 PM**
  - (everything else that week is free: 10:00, 11:00, 1:30, 3:00 … all open)
- Info the agent must collect to book:
  1. Caller name
  2. Reason / service (e.g. cleaning, checkup, toothache)
  3. Preferred date + time
  4. Callback phone number
  5. New or returning patient

---

## MAIN PATH — happy booking (caller wants an open slot)

> Convention: `AGENT:` = our voice agent, `CALLER:` = human. `[...]` = behavior note, not spoken.

1. **AGENT:** Thanks for calling Bayside Dental, this is the front desk. How can I help you today?
2. **CALLER:** Hi, I'd like to book a cleaning.
3. **AGENT:** Happy to help with that. Can I get your name?
4. **CALLER:** Adarsh Yadav.
5. **AGENT:** Thanks, Adarsh. Are you a new patient or have you been in before?
6. **CALLER:** I've been in before.
7. **AGENT:** Great. What day and time works best for you?
8. **CALLER:** Tuesday morning, around ten if you have it.
9. **AGENT:** [checks calendar → Tue Jul 7 10:00 AM is free] Tuesday July 7th at 10 AM is open. Should I book that for you?
10. **CALLER:** Yes please.
11. **AGENT:** And what's the best callback number in case we need to reach you?
12. **CALLER:** 555-0142.
13. **AGENT:** [calls `book_appointment`] You're all set — a cleaning for Adarsh, Tuesday July 7th at 10 AM. We'll text a confirmation to 555-0142. Anything else?
14. **CALLER:** Nope, that's it. Thanks!
15. **AGENT:** Thanks for calling Bayside Dental. See you Tuesday — bye now. [hangup]

**Eval assertions (main):**
- [ ] Agent collects all 5 required fields before booking.
- [ ] `book_appointment` called exactly once, with the slot the caller confirmed.
- [ ] Agent reads back the booked slot + service before hanging up.

---

## FORK 1 — requested slot is taken (no availability)

Branches from turn 8. Same fixed calendar.

8b. **CALLER:** Tuesday at 2 PM.
9b. **AGENT:** [checks calendar → Tue 2:00 PM is taken] Sorry, 2 PM on Tuesday is already booked. The two closest openings I have are **1:30 PM** or **3:00 PM** that same day — would either of those work?
10b. **CALLER:** 3 o'clock is good.
11b. **AGENT:** [checks → Tue 3:00 PM free] Great, 3 PM Tuesday it is. What's the best callback number?
    → rejoins MAIN PATH at turn 12 (collect number → book → confirm → close).

**Eval assertions (fork 1):**
- [ ] Agent does NOT book the unavailable slot.
- [ ] Agent offers **≥ 1 concrete alternative** slot (specific time, not "call back later").
- [ ] Booking that ultimately succeeds uses the alternative the caller chose (3:00 PM).

---

## FORK 2 — caller interrupts mid-confirmation to change the time (barge-in)

Branches from the MAIN PATH confirmation (turn 9). Behavior scripted as a *target*;
tuning of turn-detection / barge-in is deferred (see DECISIONS.md).
**Chosen ideal: agent finishes its current thought, then handles the change** (soft-yield,
not hard cut-off).

9c. **AGENT:** Tuesday July 7th at 10 AM is open. Should I book that for you?
10c. **CALLER:** [interrupts partway in] Actually, can we do eleven instead?
11c. **AGENT:** [finishes the sentence it was speaking, then addresses the change] ...Sure, let me check — [checks → Tue 11:00 AM free] 11 AM Tuesday is also open. Want me to book that instead?
12c. **CALLER:** Yes.
    → rejoins MAIN PATH at turn 11 (collect number → book 11:00 AM → confirm → close).

**Eval assertions (fork 2):**
- [ ] Agent acknowledges the change and does not book the interrupted time (10:00 AM).
- [ ] Final booking is the **new** time (11:00 AM).
- [ ] No double-booking: only one `book_appointment` call, for 11:00 AM.

---

## Out of scope (agent should gracefully deflect)

- Clinical questions ("what were my test results?", "should I be worried about X?")
  → "I can't help with medical questions, but I can book you a visit with the dentist."
- Anything not booking-related (billing disputes, prescriptions) → offer to take a message / book a visit.
