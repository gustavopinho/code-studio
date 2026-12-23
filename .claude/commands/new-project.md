---
description: Starts a project — preparation + phase 1 (requirements) and stops; the next phases come with /continue
argument-hint: <project-name> [repo path] [notes, tickets, documents]
---
Project **$ARGUMENTS** (section "Running a project" of CLAUDE.md). This session does only the preparation and phase 1.

0. `python studio.py retro` (≤ 10 lines): what previous projects taught — pass it on to the agents.
1. If `projects/<name>` does not exist: you need the repo path (from the arguments; if missing, ask only that) →
   `python studio.py new <name> --repo <path> [--base <branch>] [--language <lang>]`. If Claude Code cannot see the
   repo, ask the user to reopen `claude` (the repo was granted in .claude/settings.local.json) or use `/add-dir <path>`.
2. `python studio.py doctor` (record in STATE.md what is missing for the stacks) and `python studio.py map <name>`.
3. Inputs: cited tickets → `python studio.py import <name> jira|azure|github|gitlab <ids>`; documents →
   `python studio.py import <name> file <paths>`; text/screenshots from the chat → save them in `input/` with a clear name.
4. Phase 1 = follow `.claude/commands/requirements.md` for `<name>`, including its closeout (run it once, at the end). Record the user's notes in the STATE.md decisions.
5. STOP at the end of phase 1: summarize the requirements and the questions, with next action = `/continue <name>` (phase 2).
