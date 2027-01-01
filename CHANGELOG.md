# Cultinex changelog

## 1.1.0

The pricing calculator shows the area and rate behind each estimate, retains the entered area when switching units, and distinguishes quote requests from planned Automation interest. The farmer demo leads with the selected zone’s irrigation estimate.

### Rollback

Redeploy the verified v1.0.12 build and verify its health and version. This UI update requires no database rollback.

## 1.0.12

Google staff MFA, report deletion and pagination, signed-in homepage navigation and TerraSense buyer information.

### Rollback

Restore v1.0.11 after reviewing Google-only staff access. Restoring application code cannot recover deleted records.

## 1.0.11

Console selection cards, developer access management, filtered reports and Excel exports.

### Rollback

Restore v1.0.10. No schema migration is required.

## 1.0.10

Dedicated account settings pages and streamlined administrator farm and contact controls.

### Rollback

Restore v1.0.9. No database migration is required.

## 1.0.9

Staging review for account quotes, contact details, live directories and grouped farm surveys.

### Rollback

Restore v1.0.8 while retaining additive contact columns and survey data.

## 1.0.8

Claim signup identifiers at verification, improve survey mapping and staff workflows, and show area-based seasonal savings.

### Rollback

Keep the additive schema. Reconcile outstanding verification requests before restoring v1.0.7.

## 1.0.7

Add fractional pricing, pumping savings, profile editing, Andhra Pradesh survey submissions and scoped farm monitoring.

### Rollback

Keep the additive database columns. Rolling back the server restores the earlier broad administrator farm access; restrict staff access before rollback.

## 1.0.6

Calculate quotes in the entered units, link profile preferences to pricing, and manage developer grants in the database.

### Rollback

Restore v1.0.5 after reconciling Render developer access with current database permissions. Keep the additive schema.

## 1.0.5

Add regional quote area units, restrict the admin page, reject current-password reuse during recovery, reposition sign out and expand the team introduction.

### Rollback

Restore v1.0.4. A code rollback does not restore deleted accounts.

## 1.0.4

Improve signed-in navigation, dark workspace selection, farm inquiry layout and footer links. Expand FAQs and add co-founder Abhiram Varma.

### Rollback

Restore v1.0.3.

## 1.0.3

Allow the first authenticated resend immediately and identify existing accounts during signup.

### Rollback

Restore v1.0.2. Pending replacement codes may require another resend after rollback.

## 1.0.2

Verify and resend signup codes on the registration page. Hosted email signup requires an eligible mail route. Report provider submission failures and reject expired, replaced and consumed codes.

### Rollback

Redeploy production build 53e45a9. This patch uses the existing schema.

## 1.0.1

Resume interrupted farmer registrations with the original credentials. Preserve the verification email across refreshes and allow verification after a password-reset request. Fix area conversion and estimate precision, localize the farmer demo, and revise public research claims and navigation.

### Rollback

Redeploy production commit 3ea9d18. This patch uses the existing database schema.

## 1.0.0

First production candidate for cultinex.in. Includes farmer accounts, staff MFA, farm assignments, pricing inquiries and read-only irrigation estimates. Requires schema `20261225_07`.

### Rollback

Restore the previously verified production commit. Check readiness, login and farm access before reopening traffic. Preserve the database and MFA key. If the first cutover fails, keep public traffic off the new service until verification succeeds.

## 0.8.0

- Added branch checks, staged deployment verification, production approval and application rollback.
- Added public build identification and shared version information in the API and developer console.
- Updated API and testing dependencies following an advisory scan.

### Rollback

Restore the previous healthy commit using the release runbook. This build requires schema 20261225_07 and does not change the database.

## 0.7.0

Introduced permission-based workspaces and the MFA-protected developer console. This version is the legacy staging baseline.
