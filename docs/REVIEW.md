# Code review checklist

Use it in order. Each finding: `file:line` + evidence + suggestion + owner + severity (blocker/major/minor/praise).

## 1. Requirements
- Is each `AC` of the touched requirements met? (open the requirement via `map`; compare with the code, not with the method name)
- Is there extra behaviour nobody asked for? Was something from the plan left out? Messages and rules equal to the requirement?
- Do tests cite the IDs and cover the ACs (`python studio.py trace <p>`)?

## 2. Correctness
- Nulls/empties, limits, conversions, time zone, rounding (money in decimal), locale.
- Error handling: swallowed exception, generic message, coherent HTTP status, transaction rollback.
- Concurrency: race condition, lost update, idempotent reprocessing, duplicated jobs.
  Check-then-write (availability, balance, write-off) without locking the record (`SELECT ... FOR UPDATE` or equivalent)?
- Deletion: ORM cascade (`cascade="all, delete-orphan"`, `OnDelete(Cascade)`) deleting a financial or history record?
  Money received does not disappear as a side effect — undoing it is an explicit reversal.
- Derived value stored in a copy that can drift, instead of computed live?
- Old data: does the new rule work with the records that already exist (nulls, never closed, values outside the rule)?
- Load with explicit IDs without adjusting the sequence (`setval`)? `TRUNCATE ... CASCADE` reaching other tables?
- Compatibility: API/event contract changed without a version? Does the migration break the old code during deployment?

## 3. Security (summary — the security-reviewer goes deeper)
- Authorization on every new route/action (IDOR: does it filter by owner/tenant?).
- Server-side input validation; parameterized queries; escaped output (XSS); no `eval`/command with input.
- Secrets out of the code (E01/E06); personal data out of the logs; CORS and headers; validated upload (type, size, name).
- New dependencies: needed, maintained, license ok, no known CVE (`npm audit`, `dotnet list package --vulnerable`,
  `pip-audit`, `composer audit`, `mvn dependency-check`).
- Can a user change a privileged field of their own record (role, `role_id`, `is_admin`)? Permission tests with real
  login, not with a superuser fixture.
- Infra/config: client IP taken from `X-Forwarded-For` without the proxy overwriting it; `/docs`, `/redoc`,
  `/openapi.json` exposed in production; nginx headers lost (`add_header` is not inherited in a `location` with its
  own `add_header`); socket/file created with open permissions (umask); password with characters that break a
  connection URL.
- Before claiming how production behaves, read the configuration the deployment scripts generate, not just the code.

## 4. Design and repo patterns
- Right layer (rule in the domain/service, not in the controller/component/query); dependency injection like the rest.
- Duplication of a helper the repo already has; premature abstraction; new coupling between modules.
- Clear names in the repo's language; small functions; no boolean flags that change the whole behaviour.

## 5. Performance
- N+1, query in a loop, missing index for a new filter, loading everything to paginate in memory.
- Front end: unnecessary renders, large lists without virtualization, bundle bloated by whole-library imports.
- Cache: correct invalidation; external calls with a timeout.

## 6. Tests
- Do they cover the happy path, errors and limits of the ACs? Deterministic (no clock/network/order)? Meaningful assertions?
- Was a test loosened to pass? Too much mocking hiding the real integration that matters?
- Concurrency tested only on SQLite (which ignores locks)? Superuser fixture hiding a permission failure?
- Does the real entry point (app, worker, script) load outside the tests? (an import done only in conftest hides failures)

## 7. Maintenance and delivery
- Dead code, outdated comments, TODO without a recorded pending item (E05), debug logs (E03).
- Reversible migrations; new environment variables documented; feature flag for a risky change.
- Deployment with a migration: do the notes ask for a database snapshot first (rolling back the release does not undo the schema)?
- Large diff (G01): suggest splitting it.

## Verdict
APPROVED · APPROVED WITH RESERVATIONS (only major/minor items, accepted by the user) · REJECTED (n blockers).
