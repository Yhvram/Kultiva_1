# Delivery and rollback

Repository [Yhvram/Kultiva_1](https://github.com/Yhvram/Kultiva_1) uses [Cultinex delivery](https://github.com/Yhvram/Kultiva_1/actions/workflows/delivery.yml). The backup schedule stays deferred. No deployment performs database DDL or changes the Cloudflare settings.

## Daily work

| Branch | Purpose | Delivery |
| --- | --- | --- |
| feature/* | One feature from develop | Tests only, pull request to develop |
| hotfix/* | Urgent fix from main | Test through develop before promoting the same contents |
| develop | Staging | Deploy the exact tested SHA after CI |
| main | Production source | No automatic production deployment |

Use pull requests into protected branches. Both Cultinex branches require the **CI gate** on current changes. Do not force push or commit credentials. If main has advanced, merge main into develop and check that the intended release contains exactly the code tested on staging.

The gate checks backend permissions and behavior, lint, JavaScript syntax, dependencies, semantic version and changelog, PostgreSQL 16 migration and encrypted recovery, and Chrome and Firefox user journeys with synthetic records. The migration rehearsal requires full history. Restore tests use a disposable key. CI jobs have no deployment credentials.

## Staging

Cultinex deploys the shared [staging site](https://kultiva-staging.onrender.com/). After its develop workflow passes, fast-forward [Terra-Twin’s develop branch](https://github.com/abhipenumatsa/Terra-Twin/tree/develop) to the same commit. With remotes named `kultiva` and `origin` respectively, run:

```sh
git fetch kultiva develop
git push origin refs/remotes/kultiva/develop:refs/heads/develop
```

If Git rejects the update, inspect the branch histories before reconciling them. Check that both develop branches and the [staging build](https://kultiva-staging.onrender.com/health/build) report the same commit.

The GitHub environment **staging** is restricted to develop. Add the existing service's private Render hook as the environment secret `RENDER_DEPLOY_HOOK`. Keep Render auto-deploy disabled to avoid duplicate or unchecked releases. The workflow uses an explicit commit ref. The source branch in the staging Blueprint is develop. Avoid using the dashboard's Deploy latest commit if its linked branch is still main.

In Render open kultiva-staging → Settings → Deploy → Deploy Hook and copy the full URL. In GitHub open Settings → Environments → staging → Environment secrets → Add secret. Name it `RENDER_DEPLOY_HOOK`, paste the URL as the secret and save. Verify the name appears in the list. Never open the URL in a browser or share it in logs.

Each deployment checks the service identity, deploys the tested commit and polls `/health/build`. It verifies database readiness, API permissions, pricing and both public account pages. The service exposes version, environment and commit only. The developer console also shows version and build. Retry a failed staging run only for the current develop SHA. A failed check should be fixed on a branch first.

## Production approval

Keep the repository variable `PRODUCTION_ENABLED` unset until release prerequisites are complete. Infrastructure creation and first cutover require a separate operator decision. Follow [cloud deployment](cloud-deployment.md) to check email delivery, monitoring, backup recovery, database isolation, service cost, migrations, and security. Stage schema changes separately as the database owner. Require backwards-compatible changes so the previous app still works. Keep the runtime role restricted.

1. Prepare an independently approved baseline service with a healthy build identifier and production settings. The rollout job requires a known healthy prior build. Keep the service out of public traffic until the first release. Never point production hooks at staging.
2. In GitHub's **production** environment restrict deployment to main and require review by the owner. Configure a separate secret `RENDER_DEPLOY_HOOK` and environment variables `PRODUCTION_SERVICE_ID` and `PRODUCTION_ORIGIN` (HTTPS origin, no trailing slash). Confirm the correct approvals and rollback target before enabling production.
3. For a release change VERSION and the first CHANGELOG.md entry in one pull request. Include a Rollback subsection for that release. Use 1.0.0 first, then increment patch for fixes, minor for compatible features or major for breaking changes. Do not pre-create the tag.
4. Verify develop on staging and merge develop into main by pull request. Set repository variable `PRODUCTION_ENABLED=true` only after approval to enable the release process.
5. Run **Cultinex delivery** manually on main with **release** selected. Review the exact SHA, staging results and recovery plan in GitHub before approving the production job. It checks that the latest develop tree matches main and probes staging again. If the job is skipped no release occurred.
6. Render handles traffic cutover once readiness succeeds. The workflow verifies the live version and SHA, then creates a GitHub Release and v-prefixed tag with the changelog, build, workflow URL and rollback notes. Verify the Release and confirm monitoring.

## Recovery

If CI fails, no deploy starts. If the target fails to become live, inspect the Render deployment before retrying. If the target goes live but fails post-deploy probes, the job checks that the failed SHA is still current, redeploys the previous commit and verifies it. A recovered rollout still fails the job. Automatic recovery cannot repair provider outages, missing credentials, a broken build endpoint or incompatible database changes.

For manual recovery, use Render's rollback to the last verified healthy deploy and recheck `/health`, `/health/ready`, `/health/build` and login. Do not roll back data automatically. Reconcile fixes on develop, repeat staging verification and promote again. Never rewrite an existing release tag. If publishing release metadata fails after a healthy deployment, inspect the existing tag and live SHA before publishing manually.
