# Phase 5 website verification

Run the combined website from backend with the virtual environment active.
Use `python -m alembic current` to check the target and back up persistent
databases before applying pending migrations. Revision `20261224_04` adds
account_links. Existing users keep their existing sign-in flow.

```sh
python -m alembic upgrade head
python -m uvicorn app.web:app --host 127.0.0.1 --port 8010
```

## Page and action review

| Page | Actions and data |
|---|---|
| Home | Menu, settings, pricing, area units, crop choices, quote submission, FAQ, signup and sign-in links. The backend supplies example rates and stores inquiries. |
| Signup | Email and password, password visibility and confirmation. Google and phone appear according to Firebase availability. |
| Account access | Request another verification email or a reset. Enter the email code and signup password for verification. Password recovery uses a link. |
| Workspace | Login, administrator MFA, recovery codes, refresh, logout and password change. Farm counts, locations, filters, pagination and estimates use authorized API data. |
| Administrator | Create farms and farmers, assign active farmers, review assignments and browse pricing inquiries. These controls live in the authenticated workspace. |
| Farmer and administrator previews | Public illustrations with links to the workspace. The demo plots, weather, devices and sample reports are simulations. Never enter real records into demo code. |

## Email delivery

Configure the following server-only settings in backend/.env or the deployment secret store. Keep credentials out of Git.

- PUBLIC_ORIGIN is the trusted browser origin, including scheme and port. Use HTTPS except for localhost development.
- SMTP_HOST and SMTP_PORT identify a STARTTLS mail relay, normally port 587.
- SMTP_SENDER is the sender address approved by that relay.
- SMTP_USERNAME and SMTP_PASSWORD authenticate to the relay when required.

- RESEND_API_KEY enables HTTPS delivery instead of SMTP. Set SMTP_SENDER to an address on your verified Resend domain.

Restart after changing settings. With neither delivery method configured, email signup
allows immediate access and recovery is unavailable. With email enabled, new public
password accounts must verify before login or farm assignment. Existing accounts
keep their original sign-in flow. Enter the six-digit code and original password.
Codes expire in ten minutes or after five incorrect attempts. Only a keyed digest
is stored. The workspace sign-in page offers a resend after one minute.

Password reset links expire in 20 minutes. A new email invalidates the previous
code or link. A successful reset confirms email ownership, revokes existing
sessions and retains MFA requirements. Mail uses a process-local background task.
Monitor delivery errors and configure rate limits and durable delivery before launch.

## Checks

From backend run `python -m pytest -q` and `sh scripts/check_migrations.sh`.
The browser check additionally requires Playwright, installed Chrome and
Playwright Firefox. Install these in a development environment only.

```sh
python -m pip install playwright
python -m playwright install firefox
python -m scripts.check_website
```

The browser script uses temporary SQLite, a loopback server, generated test
accounts and intercepted email delivery. It exercises Chrome at 390 px and
Firefox at 1366 px. The backend tests use signed test credentials for provider
checks. No test sends real email or SMS.

## External acceptance checks

- Verify delivery to a controlled mailbox, including spam placement, both link flows and the configured HTTPS origin.
- Configure Firebase as described in the repository README. Test a Google popup and a Firebase test phone number on an authorized domain. Never put service credentials in browser code.
- Test verified model exports before displaying real field estimates. Missing or stale results stay unavailable. No equipment action is implemented.
- Have native speakers review Hindi and Telugu copy. Check a real phone and screen reader before release.
