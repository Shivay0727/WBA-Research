"""Experimental FCW overlay. Defer early escalation while timing margin remains."""
from persistent_acceleration import persistent_estimator
from score_fcw_sample import MIN_LEAD_S, TRIGGER_S, constant_speed_ttc


def deadline_estimator(report=None):
    source = None

    def track(value):
        nonlocal source
        source = value

    estimate = persistent_estimator(track)

    def screen(row):
        value = estimate(row)
        method = source
        if source == "persistent":
            gap = float(row["gap_m"])
            closing = -float(row["range_rate_mps"])
            now = float(row["time_from_onset_s"])
            delay = max(0., float(row.get("available_time_s", now))-now)
            # Illustrative closing acceleration, not a physical bound.
            horizon = MIN_LEAD_S + .1 + delay
            base = constant_speed_ttc(row)
            if gap > closing*horizon + .5*8*horizon**2 or (base is not None and base <= TRIGGER_S):
                value, method = base, "constant_speed"
            else:
                method = "deadline"
        if report:
            report(method)
        return value

    return screen


def trend_estimator(report=None, cap=8., conservative=False):
    """Use a trailing speed fit instead of a second difference of noisy gaps."""
    from collections import deque
    from math import isfinite
    from score_fcw_sample import ttc_input_state
    history = {}

    def emit(source, value):
        if report:
            report(source)
        return value

    def estimate(row):
        key = row["scenario_id"]
        _, gap, closing = ttc_input_state(row)
        try:
            now = float(row["time_from_onset_s"])
        except (ValueError, TypeError, KeyError):
            now = float("nan")
        if gap is None or not isfinite(now):
            history.pop(key, None)
            return emit("unavailable", None)
        target = row["target_id"]
        q = history.setdefault(key, deque(maxlen=5))
        if q and now <= q[-1][1]:
            return emit("obsolete", None)
        if q and (target != q[-1][0] or now-q[-1][1] > .15):
            q.clear()
        q.append((target, now, closing, gap))
        base = constant_speed_ttc(row)
        if base is not None and base <= TRIGGER_S:
            return emit("constant_speed", base)
        span = now-q[0][1]
        if len(q) == 5 and span >= .35 and closing > 0:
            avg = sum(s[2] for s in q)/5
            center = sum(s[1]-now for s in q)/5
            offsets = [s[1]-now-center for s in q]
            slope = sum(u*s[2] for u,s in zip(offsets,q))/sum(u*u for u in offsets)
            speed = avg - center*slope
            # Check integrated range rate against actual gap change.
            error = abs(q[0][3]-gap - span*(speed-.5*span*slope))
            delay = max(0., float(row.get("available_time_s",now))-now)
            h = MIN_LEAD_S + .1 + delay
            if conservative:
                h = MIN_LEAD_S + .1 + min(delay, .1)
            accel = min(slope, cap)
            if (slope >= (4.5 if conservative else 3) and error <= .35 and closing > q[2][2] and
                    gap <= speed*h + .5*accel*h*h):
                ttc = 2*gap/(speed+(speed**2+2*accel*gap)**.5)
                if ttc <= TRIGGER_S:
                    return emit("trend", ttc)
        return emit("constant_speed" if base is not None else "nonclosing", base)

    return estimate


def limited_estimator(report=None):
    return trend_estimator(report, cap=6.)


def guarded_estimator(report=None):
    return trend_estimator(report, cap=5.5, conservative=True)


def balanced_estimator(report=None):
    """Prefer corroboration when there is margin. Escalate sustained strong trends."""
    methods = {}
    def recorder(key):
        def save(value):
            methods[key] = value
        return save
    persistent = persistent_estimator(recorder("persistent"))
    trend = trend_estimator(recorder("trend"), cap=6.)

    def estimate(row):
        first = persistent(row)
        second = trend(row)
        method = methods["persistent"]
        value = first
        if method == "persistent" and methods["trend"] != "trend":
            value, method = constant_speed_ttc(row), "constant_speed"
        elif methods["trend"] == "trend" and -float(row["range_rate_mps"]) >= 3.5:
            value, method = second, "trend"
        if report:
            report(method)
        return value
    return estimate
