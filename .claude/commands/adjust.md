---
description: Applies one or several adjustment requests (from the user, the client or a review) in a batch, routing them to the right owners
argument-hint: <project> <list of what to change>
---
Request: **$ARGUMENTS**. **Start** by reading only `projects/<project>/STATE.md` and `python studio.py map <project>`.
Agent replies: only what you need to act on; do not reread whole files an agent just wrote.

1. Split the request into items. A behaviour change → first the `requirements-analyst` (new FR/AC or a change with
   history) and the `solution-architect` (task in the plan); a small pure fix → make it yourself;
   a larger one → the file owner.
   Record each item that came from the client/user: `python studio.py retro add --project <p> --origin client --phase <phase>
   --owner <agent> "<symptom>"` (+ `--code X` if QA already reported it — then the rule needs tightening).
2. An ambiguous item that is expensive to redo: ONE short question (all of them together); otherwise, execute.
3. Call each owner ONCE with all its items (different owners in PARALLEL, in a single message).
4. `python studio.py c qa <project> --stage all` (0 errors) and `python studio.py trace <project>`.
5. Show the `git diff --stat` and what changed per item; record decisions and pending items in STATE.md. Commit only with an "ok".
