"""Simulation candidate. Require repeated acceleration evidence, retain immediate TTC."""
from confirmed_acceleration import corroborated_estimator
from score_fcw_sample import TRIGGER_S, constant_speed_ttc


def persistent_estimator(report=None):
    pending = {}
    source = None

    def remember(value):
        nonlocal source
        source = value

    candidate = corroborated_estimator(remember)

    def estimate(row):
        value = candidate(row)
        key = row["scenario_id"]
        previous = pending.pop(key, None)
        if source in ("unavailable", "obsolete"):
            result, method = None, source
        else:
            result = constant_speed_ttc(row)
            method = "constant_speed" if result is not None else "nonclosing"
            if source == "corroborated" and value <= TRIGGER_S:
                now = float(row["time_from_onset_s"])
                target = row["target_id"]
                pending[key] = target, now
                if previous and previous[0] == target and 0 < now - previous[1] <= .15:
                    result, method = value, "persistent"
        if report:
            report(method)
        return result

    return estimate
