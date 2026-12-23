# QA codes (generated: `python studio.py qa --table > docs/QA.md`)

Owner `*` = owner of the file from the project.json "owners" table (or the default in `tools/core.py`).
Proven false positive: `projects/<p>/qa.json` → "ignore": [{"code", "where" (prefix), "reason"}].

| code | level | owner | what it is | how to fix |
|---|---|---|---|---|
| E01 | error | security-reviewer | secret in code (key, token, literal password, private key) | move it to an environment variable/vault; if already committed, revoke the credential |
| E02 | error | * | merge conflict marker (<<<<<<< / >>>>>>>) | resolve the conflict |
| E03 | warning | * | leftover debugging in a new line (console.log, debugger, print, var_dump, System.out...) | remove it or use the project's logger |
| E04 | warning | * | large file added to the repo (limit in limits.json) | use LFS/an artifact or do not version it |
| E05 | warning | * | new TODO/FIXME/HACK | resolve it or record it as a follow-up in STATE.md with the reason |
| E06 | error | security-reviewer | sensitive file in the repo (.env, .pem, .key, .pfx, id_rsa, credentials) | remove it from the index, add it to .gitignore, revoke what leaked |
| E07 | warning | * | SQL built with variables (possible injection) | pass the values as query parameters; table/column names only from a fixed list |
| G01 | warning | orchestrator | large diff (hard to review) | split into smaller PRs/commits per task |
| T02 | warning | test-specialist | code changed without any test changed | cover the affected acceptance criteria |
| L01 | error | * | lint/format failed | fix the linter findings (file:line in the summary) |
| L02 | error | * | type check failed | fix the reported types |
| T01 | error | test-specialist | tests failed | fix the code (or the test, if the requirement changed) |
| B01 | error | * | build failed | fix the reported compilation error |
| X01 | warning | orchestrator | stack command did not run (missing tool or timeout) | install the tool, run the stack "install" command or adjust "modules" in project.json |
| X02 | info | orchestrator | stage without a command: nothing was checked ("not run" in the summary) | if the repo has such a tool, set the command in project.json -> "modules"; do not report the stage as passed |
| R01 | error | requirements-analyst | functional requirement/business rule without acceptance criteria | write AC-NNN.k as Given/when/then |
| R02 | warning | solution-architect | requirement without a task in the plan | create the task or mark the requirement out of scope |
| R03 | error | requirements-analyst | duplicate or inconsistent requirement/criterion ID | renumber without reusing IDs |
| R04 | warning | requirements-analyst | ambiguous term in the requirement (fast, easy, adequate, etc.) | replace it with something verifiable |
| R05 | warning | requirements-analyst | non-functional requirement without a metric | give a number, limit, percentile or deadline |
| R06 | warning | requirements-analyst | requirement with an open point ([?], TBD) | adopt a hypothesis in the questions table and cite its number (Q1) instead |
| R07 | warning | test-specialist | requirement with done tasks and no test citing the ID | cite the ID in the test name/comment |
| D01 | warning | solution-architect | plan task without a requirement | link it (FR-NNN) or justify it (technical debt) |
| D02 | error | solution-architect | task cites a non-existent requirement | fix the ID |
| D03 | warning | solution-architect | task without an owner agent | add [agent] after the task ID |
