# Kultiva · TerraTwin

Use the bundled FastAPI application to serve the website and API together. This checkout includes registration, pricing inquiries, administrator MFA, farm assignments and read-only irrigation estimates.

## Local development

Follow the [backend setup](backend/README.md) for Python, database and environment settings. For a new development database, run the migrations before starting the server. From the website directory on macOS or Linux, with the virtual environment installed:

```sh
cd backend
source .venv/bin/activate
python -m alembic upgrade head
python -m uvicorn app.web:app --host 127.0.0.1 --port 8010 --reload
```

Open [Kultiva](http://127.0.0.1:8010/) directly. The VS Code Live Server shortcut on port 5500 redirects to this server when available. Otherwise it shows a static preview. Account and API features require FastAPI. To use another local port, open that server directly or set the Live Server origin's localStorage key `kultiva.previewPort` to that port.

- `app/workspace.html` provides authenticated access. Administrators enroll in MFA, then select a registered farmer and a farm under Manage.
- `app/farmer.html` and `app/admin.html` show simulated data. Weather, soil moisture and the illustrated plots are examples.
- Current estimates require valid per-farm JSON in the configured `BRAIN_PLAN_DIR`. Missing or expired estimates are unavailable. No equipment is controlled.
- Prices are examples in INR. Area is submitted in hundredths of an acre.

See [architecture](docs/ARCHITECTURE.md) and [authentication notes](PHASE3A_IMPLEMENTATION_NOTES.md) for background.

## Google and phone sign-in

Run the migrations above on existing databases too. The email and password flow works without Firebase. To enable the other methods, register a Firebase web app, enable Google and Phone under Authentication, authorize the website domain, and configure SMS regions and billing. Use HTTPS and Firebase test numbers for development.

Copy the web app values into the bundled backend's local `.env` file and restart FastAPI. Each method can be enabled independently.

```dotenv
FIREBASE_PROJECT_ID=your-project-id
FIREBASE_API_KEY=your-web-api-key
FIREBASE_APP_ID=your-web-app-id
FIREBASE_GOOGLE_ENABLED=true
FIREBASE_PHONE_ENABLED=true
```

Only public web app settings belong here. Never paste a service account key into these fields. Firebase handles Google and SMS verification. Kultiva checks the ID token and creates its own session. First Google sign-in creates a farmer profile. To link a matching password account, confirm the Kultiva password and complete any pending email verification. Phone users sign up first. Administrator accounts continue to use email and MFA.

See [Google sign-in](https://firebase.google.com/docs/auth/web/google-signin), [phone authentication](https://firebase.google.com/docs/auth/web/phone-auth) and [ID token validation](https://firebase.google.com/docs/auth/admin/verify-id-tokens).

See [Phase 5 website checks and email configuration](docs/PHASE5.md) for account verification, recovery and browser testing.

See [Phase 7 access controls](docs/PHASE7.md) for permissions, developer enrollment and maintenance mode.

See [Phase 6 cloud deployment](docs/PHASE6.md) for separate Neon and Render environments, encrypted backups, restore checks and cutover.

See [Phase 8 delivery](docs/PHASE8.md) for protected branches, staging verification, production approvals and rollback.
