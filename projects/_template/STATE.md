# Project STATE — <project>

> Single source of progress. Every command starts by reading ONLY this file (+ `python studio.py map <project>` and the
> files the phase needs) and ends by updating it. No rebuilding the conversation history.
> Written in the project language (`project.json -> "language"`); headings may be translated.

## Current phase
0 — preparation (project created; repo linked; requirements in `input/`)

| phase | what it is | command | status |
|---|---|---|---|
| 1 | requirements analysis | `/requirements <project>` | pending |
| 2 | solution design + task plan | `/design <project>` | pending |
| 3 | implementation + tests (per batch of tasks) | `/implement <project> [T-01,T-02]` | pending |
| 4 | review (code + security + requirements) | `/review-branch <project>` | pending |
| 5 | delivery (PR, changelog, notes) | `/deliver <project>` | pending |

## Completed phases
(none)

## Next action
`/continue <project>`  (= phase 1: `/requirements <project>`)

## Scope of this delivery
- Requirements included:
- Out of scope:
- Working branch:

## Pending review items (per owner agent)
"major"/"minor" items left over after the 2nd review round of each phase.

| owner agent | item | phase | source (review/round_N.md #) |
|---|---|---|---|

## Decisions taken
One line each, with the cost if it is wrong; architecture decisions become ADRs in `design/adr/`.

| # | decision | reason | cost if wrong |
|---|---|---|---|

## Questions for the user (they change the scope or the design)

-

## Usage per phase
`/usage` value given by the user at the end of each phase (Claude only records it; it does not run /usage or /clear).

| phase | date | tokens / value (/usage) |
|---|---|---|
