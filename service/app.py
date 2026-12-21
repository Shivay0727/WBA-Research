"""Simulation-only constant-speed FCW baseline API."""

import json
import logging
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, Request, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field

from scripts.score_fcw_sample import TRIGGER_S, constant_speed_ttc, ttc_input_state

from service.simulation import braking_demand, contact_risk, friction_evidence

app = FastAPI(title="WBA simulation API", version="0.1.0")


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])


class Measurement(BaseModel):
    target_id: str = Field(min_length=1)
    in_path: bool
    gap_m: float = Field(gt=0, allow_inf_nan=False)
    range_rate_mps: float = Field(allow_inf_nan=False)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/simulation/fcw")
def evaluate(measurement: Measurement):
    row = measurement.model_dump()
    row["in_path"] = "1" if measurement.in_path else "0"
    state, _, _ = ttc_input_state(row)
    ttc = constant_speed_ttc(row)
    return {
        "model": "constant-speed-v1",
        "input_state": state,
        "ttc_s": ttc,
        "warning": ttc is not None and ttc <= TRIGGER_S,
    }


class RiskMeasurement(Measurement):
    ego_speed_mps: float = Field(ge=0, allow_inf_nan=False)
    lead_acceleration_mps2: float = Field(allow_inf_nan=False)


@app.post("/v1/simulation/risk")
def risk(measurement: RiskMeasurement):
    probability = None
    if measurement.in_path:
        probability = contact_risk(measurement.gap_m, -measurement.range_rate_mps,
                                   measurement.ego_speed_mps, measurement.lead_acceleration_mps2)
    return {"model": "synthetic-logistic-v1", "horizon_s": 3.0, "contact_probability": probability}


@app.middleware("http")
async def monitor_requests(request: Request, call_next):
    if not request.client or request.client.host not in {"127.0.0.1", "::1"}:
        return Response(status_code=403)
    origin = request.headers.get("origin")
    if origin and origin != f"{request.url.scheme}://{request.headers.get('host')}":
        return Response(status_code=403)
    started = perf_counter()
    response = await call_next(request)
    logging.getLogger("uvicorn.error").info(json.dumps({
        "path": getattr(request.scope.get("route"), "path", "unmatched"), "status": response.status_code,
        "latency_ms": round((perf_counter() - started) * 1000, 3),
    }))
    return response


class PolicyMeasurement(RiskMeasurement):
    available_mu: float = Field(gt=0, le=1.5, allow_inf_nan=False)
    policy: Literal["emergency", "adaptive"]


@app.post("/v1/simulation/demand")
def demand(measurement: PolicyMeasurement):
    probability = risk(measurement)["contact_probability"]
    requested = 0.0 if probability is None else braking_demand(
        measurement.gap_m, -measurement.range_rate_mps, probability,
        measurement.available_mu, measurement.policy,
    )
    return {"simulated_deceleration_mps2": requested, "contact_probability": probability}


class TractionMeasurement(BaseModel):
    deceleration_mps2: float = Field(ge=0, allow_inf_nan=False)
    traction_limited: bool


@app.post("/v1/simulation/friction")
def friction(measurement: TractionMeasurement):
    return friction_evidence(measurement.deceleration_mps2, measurement.traction_limited)
