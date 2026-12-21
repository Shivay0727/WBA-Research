"""Estimate three-second simulated contact risk at one decision point per session."""

import csv
import json
from pathlib import Path
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng

import joblib
import numpy as np
from sklearn import __version__
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from score_fcw_sample import constant_speed_ttc

ROOT = Path(__file__).resolve().parents[1]
HORIZON_S = 3.0
STEP_S = 0.1
FEATURES = ["gap_m", "closing_speed_mps", "ego_speed_mps", "lead_acceleration_mps2"]


def session(seed):
    rng = simulation_rng(seed)
    ego = rng.uniform(8, 30)
    lead = max(0, ego - rng.uniform(-4, 10))
    gap = rng.uniform(5, 55)
    initial_acceleration = rng.uniform(-4, 1) if lead > 1 else 0
    measured_gap = max(0.1, gap + rng.gauss(0, 0.2))
    closing = ego - lead + rng.gauss(0, 0.2)
    previous_closing = ego - lead + initial_acceleration * 0.4 + rng.gauss(0, 0.2)
    estimated_acceleration = (previous_closing - closing) / 0.4
    features = [measured_gap, closing, ego, estimated_acceleration]

    # Future lead maneuver is sampled only after constructing the input snapshot.
    change_step = rng.randrange(4, 24)
    next_acceleration = rng.uniform(-6, 2)
    for step in range(round(HORIZON_S / STEP_S)):
        acceleration = initial_acceleration if step < change_step else next_acceleration
        moving_time = min(STEP_S, lead / -acceleration) if acceleration < 0 else STEP_S
        lead_distance = lead * moving_time + acceleration * moving_time**2 / 2
        # Check the minimum separation inside the step during positive acceleration.
        if acceleration > 0:
            closest = min(STEP_S, max(0, (ego - lead) / acceleration))
            if gap + (lead - ego) * closest + acceleration * closest**2 / 2 <= 0:
                return features, 1
        gap += lead_distance - ego * STEP_S
        lead = max(0, lead + acceleration * STEP_S)
        if gap <= 0:
            return features, 1
    return features, 0


def fit_model(x, y):
    model = make_pipeline(StandardScaler(), LogisticRegression(solver="liblinear", random_state=91, max_iter=500))
    return model.fit(x, y)


def main():
    out = ROOT / "artifacts" / "collision_risk"
    out.mkdir(parents=True, exist_ok=True)
    examples = [session(seed) for seed in range(10000, 15000)]
    x = np.asarray([features for features, _ in examples])
    y = np.asarray([label for _, label in examples])
    split = 4000
    truth = y[split:]
    model = fit_model(x[:split], y[:split])
    margin = (x[:, 0] - HORIZON_S * x[:, 1]).reshape(-1, 1)
    physics_model = fit_model(margin[:split], y[:split])
    ttcs = [constant_speed_ttc(dict(gap_m=g, range_rate_mps=-c, target_id="lead", in_path="1"))
            for g, c, _, _ in x[split:]]
    scores = {
        "hard_ttc": np.array([float(t is not None and t <= HORIZON_S) for t in ttcs]),
        "calibrated_physics_margin": physics_model.predict_proba(margin[split:])[:, 1],
        "logistic": model.predict_proba(x[split:])[:, 1],
    }
    report = {"horizon_s": HORIZON_S, "features": FEATURES, "sklearn": __version__,
              "training_sessions": split, "test_sessions": len(truth),
              "test_contacts": int(truth.sum()), "metrics": {}}
    for name, p in scores.items():
        report["metrics"][name] = {
            "brier": float(brier_score_loss(truth, p)),
            "average_precision": float(average_precision_score(truth, p)),
        }
    with (out / "calibration.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["method", "lower_probability", "sessions", "mean_probability", "contact_fraction"])
        for method, probabilities in scores.items():
            bins = np.minimum((probabilities * 10).astype(int), 9)
            for index in range(10):
                selected = bins == index
                if selected.any():
                    writer.writerow([method, index / 10, int(selected.sum()),
                                     probabilities[selected].mean(), truth[selected].mean()])
    delta = (scores["logistic"] - truth)**2 - (scores["calibrated_physics_margin"] - truth)**2
    rng = np.random.default_rng(91)
    draws = rng.choice(delta, (2000, len(delta)), replace=True).mean(axis=1)
    report["paired_brier_difference_95pct"] = np.quantile(draws, [0.025, 0.975]).tolist()
    with (out / "heldout_predictions.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["session_seed", "contact", *scores])
        writer.writerows(zip(range(14000, 15000), truth, *scores.values()))
    scaler, classifier = model.steps[0][1], model.steps[1][1]
    portable = dict(features=FEATURES, horizon_s=HORIZON_S, mean=scaler.mean_.tolist(),
                    scale=scaler.scale_.tolist(), weights=classifier.coef_[0].tolist(),
                    intercept=float(classifier.intercept_[0]))
    (ROOT / "service" / "collision_model.json").write_text(json.dumps(portable, indent=2) + "\n")
    joblib.dump({"features": FEATURES, "horizon_s": HORIZON_S, "model": model},
                out / "logistic.joblib")
    (out / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
