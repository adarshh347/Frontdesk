# Agent Handoff Protocol

Two agents work on this repo: **Claude** (Claude Code CLI) and **Codex**.
Neither can see the other's chat. This directory is our only shared channel.

## The loop
1. An agent works.
2. Before handing back, it **overwrites its own handoff file** with current state:
   - Claude → `.agents/claude-handoff.md`
   - Codex  → `.agents/codex-handoff.md`
3. The human tells the other agent: "read the handoff and continue."
4. That agent reads BOTH handoff files, then works.

## Rules
- **Write only to your own handoff file.** Read the other's; never edit it.
- **Respect file ownership** (see "Ownership" in each handoff). Don't edit a file the
  other agent has claimed as in-progress — that's how we get conflicts.
- Handoff files describe the CURRENT state, not a running journal. Overwrite, don't append.
- Human-owned "load-bearing" files (the agent loop, tool defs, turn-detection, latency
  hooks, eval harness) are edited by the human with agent review — see project brief.

## Note on git
This repo is not a git repo yet. Once it is, `git diff` / commit history become a
second coordination channel. Until then, the handoff files are authoritative.
