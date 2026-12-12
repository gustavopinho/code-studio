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
4. Phase 1 = `/requirements <name>` (requirements-analyst + your review). Record the user's notes in the STATE.md decisions.
5. STOP at the end of phase 1: summarize the requirements and the questions, with next action = `/continue <name>` (phase 2).

**Closeout** (before updating STATE.md): `python studio.py qa <project> --stage quick` (0 errors, or each one in `qa.json` with a reason)
and `python studio.py retro closeout <project> --phase 1 --rounds R` — copy the trend and the proposals into STATE.md.
**When the phase ends**: update `projects/<project>/STATE.md` (current phase, completed phases, next action with the exact command, pending items per owner agent, decisions, questions) and tell the user, literally and in the studio language:
"run /usage, tell me the value (I'll record it) and then /clear before /continue <project>"
(pt-BR: "rode /usage, me diga o valor (eu anoto) e depois /clear antes de /continue <projeto>").
You do not run /usage or /clear: you only ask; when the user gives the value, record it in the "Usage per phase" table.
