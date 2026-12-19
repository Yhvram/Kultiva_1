# TerraTwin Phase 2 checklist

- [ ] Install Python dependencies and start PostgreSQL.
- [ ] Set a unique local JWT secret in `backend/.env`.
- [ ] Create the first platform administrator.
- [ ] Start the FastAPI server and verify `/health`.
- [ ] Log in and test `/api/v1/auth/me`.
- [ ] Create a farmer account as admin.
- [ ] Create a farm as admin.
- [ ] Assign the farmer to the farm.
- [ ] Verify farmer sees only assigned farms.
- [ ] Verify farmer cannot access admin endpoints.
- [ ] Run `pytest -q`.
- [ ] Review and configure CORS origins for the actual frontend origin.
- [ ] Keep `.env`, database passwords and real user data out of Git.
- [ ] Add Alembic migrations and complete Phase 3 security work before production.
