---
name: requirements-analysis
description: How to write and assess requirements in code-studio — FR/NFR/BR format with IDs, Given/when/then acceptance criteria, INVEST, MoSCoW, NFR metrics, gap checklist and ambiguous terms. Use when writing, reviewing or importing requirements (requirements.md, tickets, documents).
---
# Requirements analysis — quick reference

Full guide: `docs/REQUIREMENTS.md`. Format the tools read: `docs/CONVENTIONS.md`. Content in the project language
(`project.json -> "language"`); IDs and field labels in English.

- Heading: `### FR-001 — Verb + object` (FR functional, NFR non-functional, BR business rule). IDs never reused;
  removed = **Status:** cancelled.
- Field line: `- **Priority:** Must | **Source:** PROJ-123 | **Status:** draft|approved|cancelled`.
- Criteria: `AC-001.1 — Given <context>, when <action>, then <observable result>` (same number as the requirement).
  Include errors, limits (empty/zero/maximum/duplicate), permission denied and what must NOT happen.
- NFRs always with a number: "p95 < 300 ms with 200 concurrent users", "WCAG 2.1 AA", "5-year retention".
- Forbidden ambiguous terms (QA reports R04): fast, easy, intuitive, adequate, efficient, robust, flexible, etc., and/or
  (and their Portuguese equivalents).
- Question: a line in the questions table with the best hypothesis, and its number (`Q1`) cited on the requirement.
  `[?]` only while there is no hypothesis (QA reports R06).
- Gap checklist: full CRUD? states and transitions? who can do what? audit? error messages? existing data/migration?
  integrations and their failures? notifications? reports/export? privacy law? accessibility? i18n?
- Verification: `python studio.py qa <p> --stage requirements` and `python studio.py map <p> --sections requirements`.
