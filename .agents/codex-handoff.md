# Codex Handoff

_Last updated: 2026-07-03 — Codex_

## Current Goal
Frontdesk: LiveKit-based AI phone receptionist for appointment booking.
I read `.claude/`, `.agents/`, `DECISIONS.md`, and `evals/golden_booking.md` per the human's request while Claude is currently working.

Current coordination stance: do not edit source/plumbing while Claude is active unless the human explicitly asks Codex to take over.

## Changes Made
- `.agents/codex-handoff.md`: initialized this handoff with Codex's current read-only state.

## Decisions
- Respect the existing handoff protocol: each agent writes only its own handoff file.
- Respect `DECISIONS.md`: verify all LiveKit APIs against docs/MCP before use; use a single dental booking golden case; fake deterministic calendar; soft-yield barge-in target.

## Open Questions / Blockers
- Claude appears to be awaiting/working from: git init first, then `uv` scaffold, then verified LiveKit entrypoint from docs MCP.
- LiveKit Cloud dev auth (`lk cloud auth`) is not done yet and will block running in the playground.
- Repo is still not a git repo at time of Codex read (`git status` fails with "not a git repository").

## Ownership (files you have in-progress — so Claude doesn't touch them)
- None. Codex has only updated its own handoff.

## Commands Run
- `ls -la .claude`
- `sed -n '1,240p' DECISIONS.md`
- `sed -n '1,260p' evals/golden_booking.md`
- `sed -n '1,260p' /home/adarsh-yadav/.codex/attachments/de5d22ca-00fd-4189-a812-ba965f7b61f7/pasted-text.txt`
- `find .agents -maxdepth 2 -type f -print`
- `sed -n '1,240p' .claude/settings.json`
- `sed -n '1,240p' .claude/settings.local.json`
- `git status --short`
- `sed -n '1,260p' .agents/README.md`
- `sed -n '1,320p' .agents/claude-handoff.md`
- `sed -n '1,260p' .agents/codex-handoff.md`
- `find . -maxdepth 2 -type f -not -path './.git/*' -print`
