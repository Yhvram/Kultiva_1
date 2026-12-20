"""Run on the Brain host with its Python environment and Pydantic 2."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from app.recommendations import Recommendation


def predict(checkpoint, observation):
    import numpy as np
    from terratwin.agents.ppo import load_policy
    from terratwin.agents.scheduler_net import TorchPolicy

    # Brain uses torch.load with pickle. Only accept operator-controlled checkpoints.
    net, metadata = load_policy(checkpoint, "cpu")
    obs = {key: np.asarray(observation[key], dtype=np.float32)
           for key in ("farm", "zones", "zone_mask", "action_mask")}
    f_zone, f_farm, k = metadata["dims"][:3]
    n = len(observation["labels"])
    shapes = {"farm": (1, f_farm), "zones": (1, n, f_zone),
              "zone_mask": (1, n), "action_mask": (1, n, k)}
    if k != 7 or any(value.shape != shapes[key] or not np.isfinite(value).all()
                     for key, value in obs.items()):
        raise ValueError("Invalid observation dimensions or values")
    return TorchPolicy(net, "cpu", deterministic=True)(obs, None)[0].tolist()


def generate(data, checkpoint, policy=predict):
    levels = [0, 1, 2, 3, 4, 6, 8]
    if data["hours_levels"] != levels or data["policy"] != "water-only":
        raise ValueError("Only default water-only duration levels are supported")
    labels = data["labels"]
    active, = data["zone_mask"]
    masks, = data["action_mask"]
    if not 1 <= len(labels) <= 128 or not len(labels) == len(masks) == len(active):
        raise ValueError("Invalid zone count")
    for valid, mask in zip(active, masks):
        if valid not in (0, 1) or len(mask) != 7 or any(v not in (0, 1) for v in mask):
            raise ValueError("Invalid mask")
        if valid and not any(mask):
            raise ValueError("No permitted action")
    actions = policy(checkpoint, data)
    zones = []
    for name, valid, mask, index in zip(labels, active, masks, actions, strict=True):
        if valid:
            if type(index) is not int or not 0 <= index < 7 or not mask[index]:
                raise ValueError("Disallowed action")
            zones.append(dict(zone=name, hours=levels[index]))
    plan = Recommendation(**{k: data[k] for k in ("farm_id", "source", "model_version")},
                          observed_at=datetime.fromisoformat(data["observed_at"]),
                          generated_at=datetime.now(timezone.utc),
                          expires_at=datetime.fromisoformat(data["expires_at"]), zones=zones)
    if not plan.current():
        raise ValueError("Expired observations")
    return plan


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("observation", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    plan = generate(json.loads(args.observation.read_text()), args.checkpoint)
    args.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=args.directory, delete=False, mode="w") as file:
        file.write(plan.model_dump_json())
    os.replace(file.name, args.directory / f"{plan.farm_id}.json")


if __name__ == "__main__":
    main()
