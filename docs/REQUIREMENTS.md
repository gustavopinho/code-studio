# Requirements analysis guide

## Goal
Requirements a developer implements and a tester verifies **without asking anything**. Each one with a source,
priority and an observable acceptance criterion. Written in the project language (`project.json -> "language"`);
IDs and field labels stay in English (`docs/CONVENTIONS.md`).

## Process
1. **Context**: business goal, user profiles, systems involved, what already exists in the code (Grep).
2. **Extraction**: from each source (document, ticket, screenshot, conversation) pull actions, rules, constraints and data.
3. **Writing**: one requirement per behaviour (INVEST: Independent, Negotiable, Valuable, Estimable, Small, Testable).
   Stories "As a <profile>, I want <action> so that <benefit>" are welcome in the description.
4. **Criteria** in Given/when/then (Gherkin) — happy path, errors, limits, permissions, what must not happen.
5. **Review** with the checklist below and with QA (`python studio.py qa <p> --stage requirements`).
6. **Questions**: each with the best hypothesis adopted and the impact if it is wrong. Never block on a question.

## Quality checklist (per requirement)
- [ ] Verb + object in the title; a single behaviour.
- [ ] Traceable source (ticket, document:section, conversation of <date>).
- [ ] MoSCoW priority.
- [ ] Observable criteria (screen, API response, database record, e-mail sent), not intentions.
- [ ] No ambiguous terms (fast, easy, intuitive, adequate, etc., and/or, normally, enough).
- [ ] Numbers with unit and limit (field size, minimum/maximum values, deadlines, volumes).
- [ ] No technical solution disguised as a requirement (unless it is a real constraint — then it becomes an NFR).
- [ ] No conflict with another requirement or with the current system behaviour (or the conflict is explicit).

## Gap checklist (the whole set)
- Full CRUD for each entity? States and transitions (mental diagram: from where to where, who triggers it)?
- Profiles and permissions: who sees, creates, changes, approves, deletes? Multi-company/tenant?
- Validations and error messages; mandatory fields; formats (tax IDs, dates, currency, time zone).
- Existing data: migration, compatibility, default values for old records. Every new rule gets ACs for the data that
  already exists (nulls, records never closed, values the new rule forbids).
- Legacy system: a reference for current behaviour, not a specification. Each legacy defect becomes a numbered item
  with the owner's decision (keep, fix, out of scope) — otherwise the bug is copied as a rule.
- Metrics and indicators: exact definition approved by the owner, maturation period (incomplete period marked as
  partial), data cut-off date and text a lay person understands.
- Integrations: contract, authentication, unavailability, retry, idempotency.
- Audit and history; notifications; reports and export; search, filters, sorting, pagination.
- NFR: performance (p95, volume), availability, security, privacy law (LGPD/GDPR: legal basis, retention,
  anonymization), accessibility (WCAG), browsers/devices, observability (logs, metrics).
- Declared out of scope (avoids arguments at the end).

## Assessing third-party requirements
Report `requirements/analysis_<date>.md`: table # | excerpt/requirement | problem (ambiguous, incomplete, conflicting,
not testable, no priority, disguised solution, scope) | concrete suggestion (proposed rewrite) | severity. End with the
3–5 most important questions for the product owner.
