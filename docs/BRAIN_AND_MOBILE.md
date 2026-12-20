# TerraTwin Brain and mobile rollout

## Preview the simulation

Start FastAPI from backend with `.venv/bin/python -m uvicorn app.main:app --port 8000`.
Serve only the frontend files (app, static and index.html) on localhost port 5500.
Open http://localhost:5500/app/farmer.html. In deployment, route /api/v1 to FastAPI
on the frontend origin. Keep backend files outside the static root.

GET /api/v1/brain/simulation is public. With no configuration it returns a snapshot
of the [PPO v1 noisy forecast benchmark](https://github.com/ItsSriRamRahul/TerraTwin/blob/main/docs/results/2026-11-04-ppo-v1.md).
It uses 100 simulated maize farm-seasons. Relative yield is a ratio.

To replace the snapshot, run the [Brain evaluator](https://github.com/ItsSriRamRahul/TerraTwin/blob/main/scripts/evaluate.py)
in its own prepared environment with its weather data and one trusted checkpoint.

```sh
python scripts/evaluate.py --ckpt runs/ppo_v1_gpu/best.pt --forecast-noise 1 --out results/preview.md
```

Set BRAIN_EVALUATION_FILE in backend/.env to the absolute path of results/preview.json
and restart FastAPI. Use only simulations approved for public release. The adapter reads
one ppo: entry, averages irr_mm and rel_yield and returns only the summary.
Missing or malformed configured data returns HTTP 503. No checkpoint runs in FastAPI.

## Shared backend milestones

1. Complete web sign-in before displaying private data. Use /api/v1/auth/login,
   /auth/me and /farms under the same API prefix. Send credentials with browser
   requests and tt_csrf via X-CSRF-Token for protected writes. Test refresh,
   logout, MFA and two accounts with disjoint farms. Keep demo records separate.
2. Agree with Brain maintainers on a versioned inference contract and test fixture.
   Map authorized farm and zone IDs to model inputs, including weather timestamps,
   soil state, crop stage and units. Compare one known run with the evaluator.
   Expose read-only estimates through a proposed /api/v1/farms/{id}/recommendations
   route using the existing get_farm authorization dependency. Return model version,
   observation time, expiry and units. Suppress stale or incomplete results.
3. Build a farmer-first iOS and Android client from FastAPI OpenAPI types.
   Prototype login, MFA, farm selection, simulation and recommendation details.
   Resolve native refresh and revocation first. Existing refresh expects cookies
   and CSRF. Test a cookie-aware client or design a separate rotating native session
   flow with OS-protected storage. Keep admin workflows on the web initially.
4. Test offline and expired sessions on both platforms. Scope cached summaries by
   account and farm, show last sync time and clear caches on logout. Verify a
   revoked membership cannot fetch another update. Keep device commands disabled.

## Database regression

From backend run `sh scripts/check_migrations.sh` with Docker, the project .venv
and Git history containing 0877bf4. The script creates a temporary PostgreSQL 16
container, checks both schemas and a populated upgrade, then stops the container.
