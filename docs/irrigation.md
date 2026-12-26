# Irrigation estimates and simulation

The website API runs in FastAPI. A separate Brain HTTP server is optional.
Brain writes one private JSON file per farm after inference. The site reads the
latest file when a user selects **Irrigation estimate** in the signed-in workspace.
There is no automatic sensor feed, scheduler, or pump control.

## Run the producer

Use a trusted checkout of [Brain](https://github.com/ItsSriRamRahul/TerraTwin)
with its Python dependencies and Pydantic 2, Python 3.11 or later. From the
website backend directory, run the following with that environment active.
Replace the paths with actual operator-controlled inputs. The checkpoint loader
uses pickle. Never use a user-uploaded checkpoint.

```sh
PYTHONPATH="/path/to/TerraTwin:$PYTHONPATH" python -m scripts.brain_plan \
  /private/brain/best.pt /private/brain/observation.json /private/brain/plans
```

Set BRAIN_PLAN_DIR in backend/.env to the absolute private plans directory
and restart app.web. Keep it outside all static files. The producer creates
owner-only files. Use the same service account or securely copy results to
the API host with equivalent permissions. Only the producer should write files.

## Observation contract

Use a single batch row from the matching Brain environment. Preserve feature
order, normalization and padding. For an existing NumPy observation dictionary
named obs, select farm row i with this example in the Brain environment.
Supply the actual website farm ID, ordered zone labels including padding,
checkpoint version, UTC observation time and expiry. Use timezone-aware datetimes.
The operator must verify the farm mapping and checkpoint configuration.

```python
import json
from pathlib import Path

data = {key: obs[key][i:i+1].tolist()
        for key in ("zones", "farm", "zone_mask", "action_mask")}
data.update(farm_id=website_farm_id, labels=ordered_labels,
            source="simulated", model_version=checkpoint_version,
            observed_at=observed_at.isoformat(), expires_at=expires_at.isoformat(),
            policy="water-only", hours_levels=[0, 1, 2, 3, 4, 6, 8])
Path("observation.json").write_text(json.dumps(data, allow_nan=False))
```

Use simulated for simulator observations. Only use estimated for verified field
observations. Shapes are [1,Z,F_zone], [1,F_farm], [1,Z] and [1,Z,7] respectively.
Only default water-only actions are supported. Do not use fertigation policies.
Re-run for each new observation. Before field use compare the resulting active
zone hours against deterministic TorchPolicy output on the same checkpoint and
observation, including masked actions. That comparison requires trained weights.

## Website and mobile contract

GET /api/v1/farms/{farm_id}/recommendations accepts the usual authenticated
session. Responses contain farm_id, source, model_version, observed_at,
generated_at, expires_at and zones (each with zone and hours). The file name
is the numeric website farm ID plus .json. Expiry must fall within 24 hours of
the observation. Clients should discard expired responses and clear estimates
on sign-out. No simulation benchmark is substituted for missing results.

- 401 means the session is missing or expired.
- 403 means administrator MFA is required.
- 404 means the farm is missing or inaccessible.
- 503 means no valid current result is available.

For a mobile client, account for cookie-based refresh and CSRF. Scope cached estimates to the signed-in account and farm, show their expiry, and clear them on logout.

## Public simulation

Open the farmer preview at `/app/farmer.html` on the [local site](../backend/README.md#run-the-site). GET /api/v1/brain/simulation is public. With no configuration it returns a snapshot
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
