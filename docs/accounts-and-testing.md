# Accounts and website testing

## Page and action review

| Page | Actions and data |
|---|---|
| Home | Menu, settings, pricing, area units, crop choices, quote submission, FAQ, signup and sign-in links. The backend supplies example rates and stores inquiries. |
| Signup | Email and password, password visibility and confirmation. Google and phone appear according to Firebase availability. |
| Account access | Request another verification email or a reset. Enter the email code and signup password for verification. Password recovery uses a link. |
| Workspace | Login, administrator MFA, recovery codes, refresh, logout and password change. Farm counts, locations, filters, pagination and estimates use authorized API data. |
| Administrator | Create farms and farmers, assign active farmers, review assignments and browse pricing inquiries. These controls live in the authenticated workspace. |
| Farmer and administrator previews | Public illustrations with links to the workspace. The demo plots, weather, devices and sample reports are simulations. Never enter real records into demo code. |

## Google and phone sign-in

The email and password flow works without Firebase. To enable the other methods, register a Firebase web app, enable Google and Phone under Authentication, authorize the website domain, and configure SMS regions and billing. Use HTTPS and Firebase test numbers for development.

Copy the web app values into the bundled backend's local `.env` file and restart FastAPI. Each method can be enabled independently.

```dotenv
FIREBASE_PROJECT_ID=your-project-id
FIREBASE_API_KEY=your-web-api-key
FIREBASE_APP_ID=your-web-app-id
FIREBASE_GOOGLE_ENABLED=true
FIREBASE_PHONE_ENABLED=true
```

Only public web app settings belong here. Never paste a service account key into these fields. Firebase handles Google and SMS verification. Cultinex checks the ID token and creates its own session. First Google sign-in creates a farmer profile. To link a matching password account, confirm the Cultinex password and complete any pending email verification. Phone users sign up first. Administrator accounts continue to use email and MFA.

See [Google sign-in](https://firebase.google.com/docs/auth/web/google-signin), [phone authentication](https://firebase.google.com/docs/auth/web/phone-auth) and [ID token validation](https://firebase.google.com/docs/auth/admin/verify-id-tokens).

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

From `backend/` with the virtual environment active, run `python -m pytest -q` and `sh scripts/check_migrations.sh`.
The migration check needs Docker, the project virtual environment and Git history containing commit `0877bf4`. The browser check additionally requires Playwright, installed Chrome and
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
- Configure Firebase using the settings above. Test a Google popup and a Firebase test phone number on an authorized domain. Never put service credentials in browser code.
- Test verified model exports before displaying real field estimates. Missing or stale results stay unavailable. No equipment action is implemented.
- Have native speakers review Hindi and Telugu copy. Check a real phone and screen reader before release.
