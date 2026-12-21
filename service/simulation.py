"""Pure numerical functions for the independent longitudinal simulator."""

import json
from functools import lru_cache
from math import exp
from pathlib import Path

GRAVITY = 9.81


@lru_cache(maxsize=1)
def risk_parameters():
    return json.loads(Path(__file__).with_name("collision_model.json").read_text())


def contact_risk(gap, closing_speed, ego_speed, lead_acceleration):
    model = risk_parameters()
    inputs = [gap, closing_speed, ego_speed, lead_acceleration]
    logit = model["intercept"] + sum(
        weight * (value - mean) / scale
        for value, mean, scale, weight in zip(
            inputs, model["mean"], model["scale"], model["weights"]
        )
    )
    return 1 / (1 + exp(-max(-700, min(700, logit))))


def friction_evidence(deceleration, traction_limited):
    """Level-road model. A sub-limit stop provides only a lower bound."""
    lower = max(0, deceleration / GRAVITY)
    return {"lower_bound": lower, "estimate": lower if traction_limited else None}


def advance(speed, deceleration, duration):
    motion_time = min(duration, speed / deceleration) if deceleration else duration
    distance = speed * motion_time - 0.5 * deceleration * motion_time**2
    return distance, max(0, speed - deceleration * duration)


def braking_demand(gap, closing_speed, risk, available_mu, policy):
    """Return requested simulated deceleration in m/s²."""
    if closing_speed <= 0:
        return 0.0
    limit = GRAVITY * available_mu
    if gap / closing_speed <= 1.5:
        return limit
    if policy == "adaptive" and risk >= 0.35:
        return min(limit, closing_speed**2 / (2 * max(0.1, gap - 3)))
    return 0.0
