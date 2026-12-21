"""Paired physics replay, friction observability, sensor and wear experiments."""

import csv
import json
import sys
from pathlib import Path
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng
from statistics import mean

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from service.simulation import GRAVITY, advance, braking_demand, contact_risk, friction_evidence

OUT = ROOT / "artifacts" / "vehicle_system"


def save_rows(name, rows):
    with (OUT / name).open("w", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def replay_vehicle(seed, policy):
    rng = simulation_rng(seed)
    gap = rng.uniform(6, 40)
    mu = rng.choice((0.25, 0.55, 0.85))
    ego = rng.uniform(12, 26)
    lead = ego
    lead_brake = rng.choice((0, 2, 4, 6))
    # Separate simulated traction-limit observation, available before this trial.
    evidence = friction_evidence(max(0, mu * GRAVITY + rng.gauss(0, 0.3)), True)
    estimated_mu = evidence["estimate"]
    previous_rate = 0
    previous_ego = ego
    previous_decel = 0
    peak_jerk = 0
    peak_decel = 0
    impact_speed = 0
    contact = False
    for step in range(100):
        rate = lead - ego + rng.gauss(0, 0.08)
        lead_accel = ((rate + ego) - (previous_rate + previous_ego)) / 0.1 if step else 0
        risk = contact_risk(gap, -rate, ego, lead_accel)
        target = braking_demand(gap, -rate, risk, estimated_mu, policy)
        previous_rate, previous_ego = rate, ego
        # Identical actuator lag and physical friction cap for both simulated policies.
        decel = min(mu * GRAVITY, max(0, previous_decel + max(-1, min(1, target - previous_decel))))
        decel = min(decel, ego / 0.1)
        peak_jerk = max(peak_jerk, abs(decel - previous_decel) / 0.1)
        peak_decel = max(peak_decel, decel)
        previous_decel = decel
        ego_distance, ego = advance(ego, decel, 0.1)
        lead_distance, lead = advance(lead, min(lead_brake, mu * GRAVITY), 0.1)
        gap += lead_distance - ego_distance
        if gap <= 0:
            impact_speed = max(0, ego - lead)
            contact = True
            break
    return dict(seed=seed, policy=policy, true_mu=mu, estimated_mu=estimated_mu,
                lead_braking_mps2=lead_brake, contact=contact, impact_speed_mps=impact_speed,
                peak_deceleration_mps2=peak_decel, peak_jerk_mps3=peak_jerk)


def sensor_samples(seed):
    rng = simulation_rng(seed)
    speed = rng.uniform(-5, 2)
    distance = 50.0
    previous = distance + rng.gauss(0, 0.04)
    faulty = seed % 2 == 0
    samples = []
    for step in range(1, 51):
        distance += speed * 0.1
        measured = distance + rng.gauss(0, 0.04)
        radar_rate = speed + rng.gauss(0, 0.12) + (3 if faulty and step >= 20 else 0)
        residual = abs(radar_rate - (measured - previous) / 0.1)
        previous = measured
        samples.append((step, residual))
    return faulty, samples


def sensor_trial(seed):
    faulty, samples = sensor_samples(seed)
    alarms = [step for step, residual in samples if residual > 2]
    valid = [step for step in alarms if step >= 20]
    return dict(seed=seed, injected_fault=faulty, detected=bool(faulty and valid),
                false_alarm=any(step < 20 or not faulty for step in alarms),
                detection_delay_s=(valid[0] - 20) / 10 if faulty and valid else None)


def wear_samples(seed):
    rng = simulation_rng(seed)
    initial = rng.uniform(8, 13)
    daily_wear = rng.uniform(0.015, 0.08)
    inspections = [(day, initial - day * daily_wear + rng.gauss(0, 0.15))
                   for day in (0, 15, 30, 45, 60)]
    return inspections, (initial - 3) / daily_wear, rng.uniform(90, 240)


def wear_trial(seed):
    inspections, crossing, followup = wear_samples(seed)
    days, measured = zip(*inspections)
    slope, intercept = np.polyfit(days, measured, 1)
    predicted_day = (3 - intercept) / slope if slope < 0 else None
    return dict(seed=seed, followup_day=followup, observed_service_day=crossing if crossing <= followup else None,
                censored=crossing > followup, predicted_service_day=predicted_day)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    braking = [replay_vehicle(seed, p) for seed in range(500, 750) for p in ("emergency", "adaptive")]
    sensors = [sensor_trial(seed) for seed in range(250)]
    wear = [wear_trial(seed) for seed in range(250)]
    save_rows("policy_replays.csv", braking)
    save_rows("sensor_faults.csv", sensors)
    save_rows("maintenance.csv", wear)
    observed_errors = [abs(row["predicted_service_day"] - row["observed_service_day"]) for row in wear
                       if not row["censored"] and row["predicted_service_day"] is not None]
    policies = {}
    for policy in ("emergency", "adaptive"):
        subset = [row for row in braking if row["policy"] == policy]
        policies[policy] = {key: mean(row[key] for row in subset) for key in
                            ("contact", "impact_speed_mps", "peak_jerk_mps3")}
    differences = [int(b["contact"]) - int(a["contact"]) for a, b in zip(braking[::2], braking[1::2])]
    draws = np.random.default_rng(7).choice(differences, (2000, len(differences))).mean(axis=1)
    metrics = dict(policies=policies, paired_contact_delta_interval=np.quantile(draws, [0.025, 0.975]).tolist(),
                   traction_limited_mu_mae=mean(abs(r["estimated_mu"] - r["true_mu"]) for r in braking[::2]),
                   injected_faults=sum(r["injected_fault"] for r in sensors),
                   detected_faults=sum(r["detected"] for r in sensors),
                   sessions_with_false_alarm=sum(r["false_alarm"] for r in sensors),
                   observed_wear_crossings=len(observed_errors), censored_assets=sum(r["censored"] for r in wear),
                   observed_wear_mae_days=mean(observed_errors))
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
