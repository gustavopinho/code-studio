---
name: code-studio-tools
description: Reference for the studio.py commands (map, stack, qa, trace, import, diff, pr, comment, retro, c, clean, privacy) and for project.json (repo, base, language, owners, modules, commands). Use before running studio tools or when configuring a project.
---
# code-studio tools

| command | what for |
|---|---|
| `python studio.py map <p> [--sections git,stack,structure,languages,entrypoints,largest,requirements,plan,qa]` | project overview in ~2k tokens |
| `python studio.py stack <p> [--json]` | detected modules and commands (lint, typecheck, test, build, format) |
| `python studio.py qa <p> --stage quick\|all\|static,lint,types,tests,build,requirements,trace [--base X] [--all-files] [--worktree pr-N]` | QA; exit 2 on error; details in `output/qa.json`, logs in `output/logs/` |
| `python studio.py trace <p>` | `requirements/traceability.md` (requirement → tasks → tests/code → commits) |
| `python studio.py import <p> jira\|azure\|github\|gitlab\|file ...` | inputs in `input/tickets` or `input/documents` |
| `python studio.py diff <p> [--base X]` / `pr <p> <n> [--worktree]` | review material in `review/` |
| `python studio.py comment <p> <n> <file.md>` | posts the review on the PR (asks for confirmation) |
| `python studio.py retro [add\|close\|promote\|closeout\|usage\|lessons]` | learnings |
| `python studio.py c <command> <p> ...` | runs with the log in a file and a summary ≤ 12 lines |
| `python studio.py clean <p>` | removes PR worktrees and refs |
| `python studio.py privacy [--all-files\|--install-hook]` | blocks client projects and personal data in the studio's git (P01–P07); exit 2 on error |
| `python studio.py new <p> --repo <path> [--base X] [--language pt-BR]` / `link <p>` / `doctor` | create/link a project, check the environment |

`project.json`: `repo` (absolute path), `base` (branch), `language` (artifacts and replies; default = `config.json ->
"language"`, then pt-BR), `owners` ({"agent": ["glob", ...]}, in order, before the default table), `default_owners`
(false turns the default off), `modules` ([{"path", "stack", "commands": {"test": "...", "lint": null}}]),
`extra_commands` (run at the root), `require_tests` (T02), `conventions` (text for the agents).
Commands with `{files}` (e.g. `lint_files`) are used by the hook on the edited file only.
