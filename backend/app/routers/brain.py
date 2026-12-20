"""Public, aggregate simulation metrics only. Never expose farm observations."""
import json
from statistics import fmean

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, FiniteFloat

from app.config import settings

router = APIRouter(prefix="/brain", tags=["brain"])


class Simulation(BaseModel):
    source: str
    seasons: int
    irrigation_mm: float
    relative_yield: float


class Evaluation(BaseModel):
    irr_mm: list[FiniteFloat] = Field(min_length=1)
    rel_yield: list[FiniteFloat] = Field(min_length=1)


@router.get("/simulation", response_model=Simulation)
def simulation():
    if settings.brain_evaluation_file is None:
        # ItsSriRamRahul/TerraTwin docs/results/2026-11-04-ppo-v1.md, noisy forecasts
        return Simulation(source="Published PPO v1 benchmark (4 Nov 2026)", seasons=100,
                          irrigation_mm=405, relative_yield=0.959)
    try:
        with settings.brain_evaluation_file.open("rb") as stream:
            raw = stream.read(8_388_609)
        if len(raw) > 8_388_608:
            raise ValueError
        runs = json.loads(raw)
        if not isinstance(runs, dict):
            raise ValueError
        policies = [v for k, v in runs.items() if k.startswith("ppo:")]
        if len(policies) != 1:
            raise ValueError
        data = Evaluation.model_validate(policies[0])
        if len(data.irr_mm) != len(data.rel_yield) or min(data.irr_mm) < 0 or min(data.rel_yield) < 0:
            raise ValueError
        return Simulation(source="Imported PPO evaluation", seasons=len(data.irr_mm),
                          irrigation_mm=fmean(data.irr_mm), relative_yield=fmean(data.rel_yield))
    except (OSError, ValueError, OverflowError, RecursionError):
        raise HTTPException(503, "Simulation unavailable") from None
