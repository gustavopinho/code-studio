---
description: Phase 1 — requirements analysis (documents, tickets, screenshots) or assessment of existing requirements
argument-hint: <project> [extra tickets/documents or "assess"]
---
Request: **$ARGUMENTS**. Start by reading only `projects/<project>/STATE.md` and `python studio.py map <project> --sections requirements,structure`.

1. New inputs in the arguments (ticket ids, document paths) → `python studio.py import ...` before anything else.
2. Call the `requirements-analyst` with: the project, the project language, the inputs (list of files in `input/`),
   the user's notes and the retro lessons. If the request is to "assess"/"analyze" existing requirements, ask for the
   report `requirements/analysis_<date>.md` instead of rewriting.
3. Read `requirements.md` (or the analysis) yourself: requirements without a verifiable criterion, conflicts, vague
   scope and questions without a hypothesis go back to the analyst in a single call (at most 2 rounds).
4. Questions that change scope: show them to the user all together, each with the adopted hypothesis (do not block).

**Closeout** (before updating STATE.md): `python studio.py qa <project> --stage requirements` (0 errors, or each one in `qa.json` with a reason)
and `python studio.py retro closeout <project> --phase 1 --rounds R` — copy the trend and the proposals into STATE.md.
**When the phase ends**: update `projects/<project>/STATE.md` (current phase, completed phases, next action with the exact command, pending items per owner agent, decisions, questions) and tell the user, literally and in the studio language:
"run /usage, tell me the value (I'll record it) and then /clear before /continue <project>"
(pt-BR: "rode /usage, me diga o valor (eu anoto) e depois /clear antes de /continue <projeto>").
You do not run /usage or /clear: you only ask; when the user gives the value, record it in the "Usage per phase" table.
