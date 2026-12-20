# Browser workspace

From the repository's backend directory, with PostgreSQL running and the migrated
database configured in .env, start the combined local site and API.

```sh
.venv/bin/python -m uvicorn app.web:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/ and select **Sign in**. The static preview pages
remain public and simulated. The workspace uses same-origin /api/v1 requests.
For separate hosting, proxy /api/v1 to FastAPI on the website origin.
Never publish the repository root as a static directory.

Use an existing account. For an empty installation, review scripts/create_admin.py
and run `.venv/bin/python -m scripts.create_admin --email you@example.com --name "Your Name"` from backend with your own email and name. Enter the password at the prompt.
An administrator signs in with a password, generates an authenticator key, verifies
a six-digit code, saves the single-use recovery codes and signs in again.
Enabling MFA revokes earlier sessions. Keep the MFA encryption key stable.

Admins can create farms and farmer accounts. Record the returned farmer ID for
assignment. Farmers see only assigned farms. Signing out ends the current session.
The browser uses HttpOnly authentication cookies and sends X-CSRF-Token on writes.
Use HTTPS and configure production secrets and secure cookies before deployment.
