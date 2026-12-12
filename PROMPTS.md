# Ready-made prompts (Claude Code, in the studio folder)

## Full project from tickets and documents
```
/new-project shop_orders C:/dev/shop
Jira tickets PROJ-210, PROJ-211 and PROJ-215 (order cancellation epic) and the spec in
C:/docs/cancellation.docx. .NET back end, Angular front end. Only the Must items in this delivery. Branch: feature/PROJ-210-cancellation.
```
Then, each session: `/continue shop_orders`.

## Requirements analysis only (no implementation)
```
/requirements shop_orders assess
Assess the requirements of Azure DevOps work items AB-4521 to AB-4530: ambiguities, gaps, conflicts and what is
missing to estimate. I want the questions for the PO at the end.
```
```
/import shop_orders github --label requirement
/requirements shop_orders
```

## Implement a specific batch
```
/implement shop_orders T-03,T-04,T-05
```

## Review my branch before opening the PR
```
/review-branch shop_orders --base develop
Focus on the performance of the new queries and on authorization of the cancellation routes.
```

## Review a colleague's PR (GitHub, Azure DevOps or GitLab)
```
/review-pr shop_orders 482
Check it against the criteria of the ticket cited in the description. If it is fine, post the report on the PR.
```

## Batch of adjustments
```
/adjust shop_orders
1) cancellation must ask for a reason (fixed list + "other" with free text); 2) cancellation e-mail cc'd to
finance; 3) the "Cancel" button disappears once the order is invoiced; 4) fix the N+1 pointed out in the review.
```

## Delivery
```
/deliver shop_orders 2.4.0
```

## Improve the studio itself (separate session)
```
Add Flutter project detection to the studio (pubspec.yaml: flutter analyze, flutter test, flutter build) and a
QA rule that warns when a new endpoint has no authorization test. Implement it with tests in
tools/tests, update docs/QA.md (python studio.py qa --table) and docs/CONVENTIONS.md.
```
