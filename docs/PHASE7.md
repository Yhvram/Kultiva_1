# Phase 7 · Workspace and developer access

Apply Alembic revision `20261225_07` with the migration owner after a separate restore rehearsal. It adds nullable crop and subscription preferences, a session MFA marker and a single versioned platform settings record. The initial settings preserve registrations, estimates and inquiries. Developer access defaults to nobody.

## Personal and farm controls

Farmers edit their own name, username and plan preference and update the current crop for assigned farms. Clearing the crop removes it. The membership check also protects estimates. Plan preferences do not activate billing, entitlements or physical automation.

Administrators with MFA can create and assign farms, remove assignments, create or suspend farmer accounts, update customer preferences, view inquiries and review operational audit events. Suspension revokes sessions. The account list excludes staff. Removing an assignment revokes that farmer's access to the farm. The public demos never change real records.

## Private console

Only an active password account with the developer role **and** an explicit entry in server-side DEVELOPER_ACCESS can enroll. The setting is a JSON object keyed by lowercase email. An empty array grants diagnostics, platform controls and the audit feed. Optional grants are `farms` for all farms, assignment, crop changes and estimates, and `inquiries` for customer inquiries. Example for an illustrative address only:

```json
{"operator@example.org":["farms","inquiries"]}
```

Role changes are an operator task. Verify the identity, password setup, pending verification status and memberships first. In one transaction lock the user, revoke all old sessions, invalidate outstanding account links, change the role and audit the change. Never expose developer assignment through public signup, profile edits or admin APIs. Remove the environment entry and revoke sessions to withdraw access. Never paste real credentials into Git.

1. Use **Sign in** with email and Kultiva password. Linked Google identities cannot issue staff sessions.
2. Choose **Generate setup key**, enter it in an authenticator and verify the code. Save the single-use recovery codes privately.
3. Sign back in using **Staff sign-in** and a current code. Select **Open developer console** or visit `/developer`.
4. Each operational write requires the current password again. After a session expires, return to the workspace to refresh or sign in again.

The console samples API health and readiness once a minute while visible. It shows database latency, build, subscription totals and local AI file availability. The model version is a filter for already generated plans. Clear it to accept any current version. No model is deployed and no equipment is operated. Render independently enforces deployment permissions. The console cannot trigger releases, run shell commands, access secrets or promote accounts.

Maintenance pauses new accounts, pricing submissions, farm, profile, plan and account administration changes. Reads, security operations, sign-in and developer settings remain available. A conflicting settings revision is rejected. Refresh to review the newest values before retrying. Staff actions and feature changes are recorded in the audit log. Raw session identifiers and account secrets are excluded from the audit display.

## Verification

Run the backend tests, the browser check and the encrypted migration rehearsal described in [Phase 6](PHASE6.md). Keep the production release, R2 activation, CI/CD, mobile packaging, inference and billing separate from this staging change.
