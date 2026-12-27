# Cultinex · TerraTwin

Cultinex is a farm management website. Farmers sign in to view assigned farms and irrigation estimates. Administrators manage accounts and assignments. The public dashboard previews use simulated data, and the pricing form provides example rates in INR.

## Run locally

Follow the [backend setup](backend/README.md) to configure PostgreSQL, apply migrations and start the site. Open [Cultinex on port 8010](http://127.0.0.1:8010/) and choose **Sign in** or **Sign up**. FastAPI serves the pages and API from the same origin.

## Guides

| To | Read |
|---|---|
| Configure sign-in, verification email or password recovery | [Accounts and website testing](docs/accounts-and-testing.md) |
| Assign farms, enroll staff or manage permissions | [Workspace access](docs/workspace-access.md) |
| Prepare a Brain export or interpret an estimate | [Irrigation estimates and simulation](docs/irrigation.md) |
| Test a change, update both repositories or verify staging | [Delivery and rollback](docs/releases.md) |
| Configure hosting or migrate a database | [Cloud deployment](docs/cloud-deployment.md) |
| Set up backups or rehearse recovery | [Production backups](docs/backups.md) |

## Repository layout

| Path | Contents |
|---|---|
| `index.html`, `app/`, `static/` | Landing page, workspace, public demos and browser assets |
| `backend/app/` | FastAPI routes, data models and access controls |
| `backend/migrations/`, `backend/tests/`, `backend/scripts/` | Schema history, tests and operator commands |
| `.github/workflows/`, `render.yaml`, `deploy/` | CI, backups and Render configuration |

[Open staging](https://kultiva-staging.onrender.com/) · [Release history](CHANGELOG.md)
