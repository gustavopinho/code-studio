---
description: Phase 5 — PR description, changelog and deployment notes; opens/updates the PR only with confirmation
argument-hint: <project> [version] [platform]
---
Project **$ARGUMENTS**. Start by reading only `projects/<project>/STATE.md`.

1. Preconditions: review APPROVED (or with reservations accepted by the user), `python studio.py c qa <project> --stage all`
   with no errors and `python studio.py trace <project>` up to date. If something fails, stop and say what is missing.
2. `delivery-writer`: `delivery/pr.md`, `delivery/changelog.md`, `delivery/notes.md` (+ the repo's README/CHANGELOG if usage changes).
3. Show the user the summary and ask how to publish: push of the branch and opening of the PR
   (GitHub: `gh pr create --base <base> --title "..." --body-file projects/<p>/delivery/pr.md`; Azure DevOps/GitLab:
   via the website or the user's CLI). Nothing is sent without an explicit "ok".
4. Reply with: what was delivered (requirements met), where the files are, decisions adopted, pending items and
   (last) questions that would change something.

**Closeout** (before updating STATE.md): `python studio.py qa <project> --stage all` (0 errors, or each one in `qa.json` with a reason)
and `python studio.py retro closeout <project> --phase 5 --rounds R` — copy the trend and the proposals into STATE.md.
**When the phase ends**: update `projects/<project>/STATE.md` (current phase, completed phases, next action with the exact command, pending items per owner agent, decisions, questions) and tell the user, literally and in the studio language:
"run /usage, tell me the value (I'll record it) and then /clear before /continue <project>"
(pt-BR: "rode /usage, me diga o valor (eu anoto) e depois /clear antes de /continue <projeto>").
You do not run /usage or /clear: you only ask; when the user gives the value, record it in the "Usage per phase" table.
