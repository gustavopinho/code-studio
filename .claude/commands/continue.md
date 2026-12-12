---
description: Resumes a project from STATE.md and runs ONLY the next phase (one phase per session)
argument-hint: <project> [/usage value of the previous phase]
---
Project **$ARGUMENTS**. Read only `projects/<project>/STATE.md` (if it does not exist, create it from
`projects/_template/STATE.md` looking at what already exists in requirements/, design/, review/ and delivery/) and
`python studio.py map <project>`.
If the message brings the `/usage` value of the previous phase, record it first in the "Usage per phase" table
and with `python studio.py retro usage <project> <value>`. Read `python studio.py retro` (≤ 10 lines) before starting.

Run only the phase given in "Next action", following its command:
1 → `/requirements` · 2 → `/design` · 3 → `/implement` (one batch per session) · 4 → `/review-branch` · 5 → `/deliver`.
Do not move on to the following phase in the same session.
