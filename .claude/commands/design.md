---
description: Phase 2 — solution design, ADRs and task plan with owner and requirement
argument-hint: <project> [technical constraints]
---
Project **$ARGUMENTS**. Start by reading only `projects/<project>/STATE.md` and `python studio.py map <project>`.

1. Call the `solution-architect` with the project, the project language, the user's constraints and the retro lessons.
2. Check `plan.md`: every task with a requirement (or justified debt) and an owner; small size; order data →
   back end → front end; tests alongside; what can run in parallel. `[qa:requirements]` with no errors (D01–D03, R02).
3. If the default owner split does not suit the repo, adjust `project.json -> "owners"` (globs) — you own project.json.
4. Agree on the working branch with the user (`feature/<ticket>-<summary>`) and record it under "Scope of this delivery".
   Show the design summary and the risks; big decisions are in the ADRs.

**Closeout** (before updating STATE.md): `python studio.py qa <project> --stage quick` (0 errors, or each one in `qa.json` with a reason)
and `python studio.py retro closeout <project> --phase 2 --rounds R` — copy the trend and the proposals into STATE.md.
**When the phase ends**: update `projects/<project>/STATE.md` (current phase, completed phases, next action with the exact command, pending items per owner agent, decisions, questions) and tell the user, literally and in the studio language:
"run /usage, tell me the value (I'll record it) and then /clear before /continue <project>"
(pt-BR: "rode /usage, me diga o valor (eu anoto) e depois /clear antes de /continue <projeto>").
You do not run /usage or /clear: you only ask; when the user gives the value, record it in the "Usage per phase" table.
