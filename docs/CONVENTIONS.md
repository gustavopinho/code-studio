# code-studio conventions

## Identifiers
| prefix | what it is | where it lives | example |
|---|---|---|---|
| `FR-NNN` | functional requirement | `requirements/requirements.md` (`###` heading) | `### FR-012 — Cancel order` |
| `NFR-NNN` | non-functional requirement (always with a metric) | same | `### NFR-003 — Search response time` |
| `BR-NNN` | business rule | same | `### BR-004 — A paid order can only be cancelled within 7 days` |
| `AC-NNN.k` | acceptance criterion of requirement NNN | line inside the requirement | `AC-012.2 — Given ..., when ..., then ...` |
| `T-NN` | task | `design/plan.md` | `- [ ] T-07 [backend-developer] (FR-012, BR-004) ...` |
| `NNNN-title` | architecture decision (ADR) | `design/adr/` | `0002-queue-for-notifications.md` |

IDs are never reused. A removed requirement gets **Status:** cancelled (it stays in the file). Imported tickets keep
their source ID: `PROJ-123` (Jira), `AB-4521` (Azure DevOps), `GH-12` (GitHub), `GL-7` (GitLab) — in the requirement's
**Source** field.

The IDs and field names stay in English whatever the project language; titles, descriptions and criteria are written
in the project language (`project.json -> "language"`). The tools also accept the Portuguese labels (`**Prioridade:**`,
`**Origem:**`, statuses such as `rascunho`/`cancelado`).

## Format the tools read
- Requirement: heading `### FR-001 — Title` (2 to 4 `#`), fields `**Priority:**`, `**Source:**`, `**Status:**` on the
  same line separated by `|`; one criterion per line, starting with `AC-001.k` (after the bullet); an AC in the
  middle of a line is a citation. The block ends at the next heading. A question's number (`Q1`) marks the requirement
  that depends on its hypothesis; `[?]` marks a point with no hypothesis yet.
- Task: `- [ ] T-01 [agent] (FR-001, BR-002) description — files`. `[x]` done, `[~]` in progress.
- Traceability in the repo: the ID appears in the name or a comment of the test (`# FR-001 AC-001.2`, `it('FR-001 ...')`,
  `[Fact(DisplayName = "FR-001 ...")]`) and in the commit message (`feat(orders): cancel — FR-012`).

## Priority and severity
- Priority (MoSCoW): **Must**, **Should**, **Could**, **Won't** (for now).
- Severity (review and QA): **blocker** = fix in this phase; **major** = real risk, goes to the pending list if
  left over; **minor** = style/naming; **praise** = what should be kept. QA: `error` blocks; `warning` informs.
- Review verdict: **APPROVED**, **APPROVED WITH RESERVATIONS**, **REJECTED**.

## Git
- Branch: `feature/<ticket>-<summary>`, `fix/<ticket>-<summary>` (or whatever pattern the repo already uses).
- Commits: Conventional Commits — `type(scope): imperative summary — FR-NNN` (`feat`, `fix`, `refactor`, `test`,
  `docs`, `chore`, `perf`, `build`, `ci`). One commit per task when possible. Commit messages follow the repo's
  language, or the project language if the repo has no pattern.
- Commit, push, merge, rebase, reset, checkout and PR comments ask for confirmation (`.claude/settings.json`);
  `push --force` is forbidden.

## Owners of repo files
Order: `project.json -> "owners"` (globs, first match wins) → default table (`tools/core.py`):
tests → data (migrations, SQL) → front end (tsx, jsx, vue, html, css, components, pages) → back end (cs, java, py, go,
php, ts, js...) → documentation (md). No owner: orchestrator. Example for a monorepo:
```json
"owners": {
  "test-specialist": ["**/*.spec.ts", "Api.Tests/**"],
  "frontend-developer": ["web/**"],
  "backend-developer": ["Api/**", "worker/**"]
}
```

## Modules and commands
The stack is detected by markers (package.json, pyproject/requirements, .sln/.csproj, pom.xml, build.gradle,
composer.json, go.mod, Cargo.toml) up to 3 folder levels deep. Override in `project.json`:
```json
"modules": [{"path": "web", "stack": "node", "commands": {"test": "npm run test:ci", "lint": null}}],
"extra_commands": {"lint": "pre-commit run --all-files"}
```
Keys: `lint`, `format`, `typecheck`, `test`, `build` and `lint_files` (with `{files}`, used by the hook).
