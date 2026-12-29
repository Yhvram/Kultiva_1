# Workspace access

Open **Sign in** from the home page. Administrators enroll an authenticator at first login, save their single-use recovery codes and sign in again. Enabling MFA revokes earlier sessions.

## Personal and farm controls

Farmers edit their own name, username and plan preference and update the current crop for assigned farms. Clearing the crop removes it. The membership check also protects estimates. Plan preferences do not activate billing, entitlements or physical automation.

Administrators with MFA can create and assign farms, remove assignments, create or suspend farmer accounts, update customer preferences, view inquiries and review operational audit events. Suspension revokes sessions. The account list excludes staff. Removing an assignment revokes that farmer's access to the farm. The public demos never change real records.

## Private console

Developer access requires an active password account, the developer role, a database grant and staff MFA. From the backend directory, configure DATABASE_URL for the intended environment and run the operator command for a verified, dedicated staff email:

```sh
python -m scripts.staff_access --email operator@example.org --role developer --grant farms --grant inquiries
```

Omit either grant to remove that permission. A developer with no optional grants can see diagnostics, change platform controls and read the audit feed. Use `--role admin` for administrator access or `--role farmer` to withdraw staff access. Each invocation replaces the role and grants, records the change and revokes sessions. The user signs in again. No deployment is required. Keep an active administrator when withdrawing access.

The v1.0.6 migration marks existing developer accounts for one-time import of their existing Render allowlist entries at startup. Later edits use the database exclusively.

1. Use **Sign in** with email and Cultinex password. Linked Google identities cannot issue staff sessions.
2. Choose **Generate setup key**, enter it in an authenticator and verify the code. Save the single-use recovery codes privately.
3. Sign back in using **Staff sign-in** and a current code. Select **Open developer console** or visit `/developer`.
4. Each operational write requires the current password again. After a session expires, return to the workspace to refresh or sign in again.

The console samples API health and readiness once a minute while visible. It shows database latency, build, subscription totals and local AI file availability. The model version is a filter for already generated plans. Clear it to accept any current version. No model is deployed and no equipment is operated. Render independently enforces deployment permissions. The console cannot trigger releases, run shell commands, access secrets or promote accounts.

Maintenance pauses new accounts, pricing submissions, farm, profile, plan and account administration changes. Reads, security operations, sign-in and developer settings remain available. A conflicting settings revision is rejected. Refresh to review the newest values before retrying. Staff actions and feature changes are recorded in the audit log. Raw session identifiers and account secrets are excluded from the audit display.
