# Requirements — <project>

> Owner: requirements-analyst. Format read by the tools (`studio.py qa`, `trace`, `map`) — keep the headings
> `### FR-NNN — Title`. FR = functional, NFR = non-functional, BR = business rule. IDs are never reused;
> a removed requirement keeps **Status:** cancelled. Criteria: `AC-NNN.k` with the same NNN as the requirement.
> Content in the project language; IDs and field labels (`**Priority:**`, `**Source:**`, `**Status:**`) in English.

## 1. Context and goal
- Problem / business goal:
- Users / profiles:
- Sources: (input/documents/..., input/tickets/...)

## 2. Functional requirements

### FR-001 — <verb + object>
- **Priority:** Must | **Source:** <ticket or document:section> | **Status:** draft
- **Description:** As a <profile>, I want <action> so that <benefit>.
- **Acceptance criteria:**
  - AC-001.1 — Given <context>, when <action>, then <verifiable result>.
- **Notes:** dependencies, screens, affected APIs.

## 3. Business rules

## 4. Non-functional requirements
(performance, security, availability, accessibility, privacy law, compatibility — always with a metric)

## 5. Out of scope

## 6. Glossary

## 7. Questions and assumptions
| # | question | best adopted hypothesis | impact if wrong | requirement |
|---|---|---|---|---|
