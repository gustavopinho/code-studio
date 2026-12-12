# code-studio

A development studio for **Claude Code (CLI) on Windows** (it also works on Linux/macOS): from requirements
(documents, Jira, Azure DevOps, GitHub, GitLab, screenshots) to tested, reviewed and delivered code in any stack —
driven by **9 specialist agents** (requirements, architecture, back end, front end, data, tests, code review,
security and delivery), with automatic checks on every edit and learning across projects.

The orchestrator lives in `CLAUDE.md`; agents own files (so they can work in parallel); one phase per session with
`STATE.md`; `studio.py map/qa/retro` keep the token cost low.

**Language:** the studio itself (code, instructions, agents) is in English. Conversation and project artifacts
(requirements, plan, reviews, PR text) use the configured language — `config.json -> "language"` (default `pt-BR`),
overridable per project in `project.json -> "language"` or with `studio.py new --language en`.

## 1. Install (once)
1. **Python 3.10+** — https://www.python.org/downloads/ (tick "Add python.exe to PATH"). The core has no dependencies.
2. **Git for Windows** and **Claude Code** — https://docs.claude.com/en/docs/claude-code
3. Optional, depending on what you use:
   - PDF requirements: `py -m pip install -r requirements.txt` (PyMuPDF).
   - GitHub (issues and PRs): **gh** — https://cli.github.com and `gh auth login`.
   - Jira: environment variable `JIRA_TOKEN` (API token) + `config.json` (copy `config.example.json`).
   - Azure DevOps: `AZURE_DEVOPS_PAT` (Work Items: read; Code: read and write to comment) + `config.json` if origin is not Azure.
   - GitLab: `GITLAB_TOKEN` (scope `api`) + `config.json` for self-hosted GitLab.
   - Your stacks' tools on the PATH (node/npm/pnpm, dotnet, java/mvn/gradle, php/composer, go, cargo, ruff/pytest).
4. Check: `studio.bat doctor`

Tokens: **only** in environment variables (e.g. `setx JIRA_TOKEN "..."` and reopen the terminal) — never in `config.json`.

## 2. A project
```bat
studio.bat new shop_orders --repo C:/dev/shop --base develop
```
This creates `projects\shop_orders\` (state, requirements, design, reviews) and grants Claude Code access to the repo in
`.claude\settings.local.json`. The code stays in the repo only. Open Claude Code **in the studio folder** (`claude`) and ask:
```
/new-project shop_orders  Tickets PROJ-210 and PROJ-211; spec in C:/docs/orders.docx. Tight deadline: Must only.
```
Then one phase per session: `/continue shop_orders` (requirements → design → implementation in batches → review → delivery).

Standalone review of a PR (GitHub, Azure DevOps or GitLab):
```
/review-pr shop_orders 482
```
See `PROMPTS.md` for more examples.

## 3. How it works
| stage | agent(s) | tool | output |
|---|---|---|---|
| input | — | `studio.py import` (Jira, Azure DevOps, GitHub, GitLab, PDF/DOCX/XLSX/MD) | `input/tickets`, `input/documents` |
| requirements | requirements-analyst | `qa --stage requirements` (IDs, criteria, ambiguity, metrics) | `requirements/requirements.md` |
| design | solution-architect | `map`, `qa` (tasks × requirements) | `design/architecture.md`, `plan.md`, `adr/` |
| code | backend, frontend, data, tests (in parallel by owner) | post-edit hook, `qa --stage all` (lint, types, tests, build of the detected stack) | commits in the repo |
| review | code-reviewer + security-reviewer | `diff`, `pr --worktree`, `trace`, `comment` | `review/round_N.md`, `review/pr_N/` |
| delivery | delivery-writer | `trace` | `delivery/pr.md`, `changelog.md`, `notes.md` |

Stacks detected automatically (monorepos too, up to 3 levels): Node/TypeScript (npm, pnpm, yarn, bun; React,
Angular, Vue, Next, Nest), Python (pytest, ruff, Django, FastAPI, Flask), .NET (sln/csproj), Java (Maven, Gradle),
PHP (Composer, PHPUnit, PHPStan, Laravel), Go and Rust. Any command can be overridden in `project.json`.

## 4. Security and git
- `.claude/settings.json` asks for confirmation on `commit`, `push`, `merge`, `rebase`, `reset`, `checkout` and PR
  comments, and forbids `push --force` and reading `.env`/keys.
- QA blocks secrets in code (E01) and sensitive files outside `.gitignore` (E06).
- Privacy of the studio itself: `python studio.py privacy` (P01–P07) blocks project files, client names, e-mails,
  personal paths, CPF/CNPJ and secrets from the studio's git. Install the pre-commit hook once with
  `python studio.py privacy --install-hook`; extra private terms go in `privacy.local.json`
  (template in `privacy.example.json`).
- PR review runs in a separate **worktree** (`output/worktrees/pr-N`): your current branch is not touched.
  `studio.bat clean <p>` removes the worktrees.

## 5. Tips
- Turn the hook off temporarily: `set CODESTUDIO_HOOK=0` or create `.claude\hooks\DISABLED`.
- The studio's own tests: `py -m unittest discover -s tools/tests -v`.
- Improvements to the studio (new stack, new QA rule): in a separate session, with tests — see `PROMPTS.md`.

## License
MIT — see `LICENSE`.
