---
description: Early verification — runs QA and summarizes it in up to 10 lines
argument-hint: <project> [quick|all|static,lint,tests,...]
---
Project **$ARGUMENTS**. Run `python studio.py c qa <project> --stage <stage, default all>`. Reply in up to 10 lines:
totals per stage and each error with its owner (codes in docs/QA.md) and the file:line to fix. Do not open whole files.
A proven false positive → `projects/<project>/qa.json` → "ignore" with a reason (retro warns when a rule is ignored too often).
