"""Causal experimental TTC estimate with independent signal consistency checks."""
from collections import deque
from math import isfinite

from score_fcw_sample import constant_speed_ttc, ttc_input_state


def corroborated_estimator(report=None):
    tracks = {}

    def emit(source, value):
        if report is not None:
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
            tracks.pop(key, None)
            return emit("unavailable", None)
        target = row["target_id"]
        samples = tracks.setdefault(key, deque(maxlen=5))
        if samples:
            old, t, _, _ = samples[-1]
            if now <= t:
                return emit("obsolete", None)
            if old != target or now-t > .15:
                samples.clear()
        samples.append((target, now, gap, closing))
        base = constant_speed_ttc(row)
        if len(samples) == 5 and closing > 0:
            _, start, first_gap, _ = samples[0]
            _, middle, mid_gap, _ = samples[2]
            span = now-start
            if span >= .35 and min(middle-start, now-middle) >= .15:
                # Differences of mean closing speeds on adjacent time intervals.
                early = (first_gap-mid_gap)/(middle-start)
                recent = (mid_gap-gap)/(now-middle)
                gap_accel = 2*(recent-early)/span
                mean_t = sum(t-start for _, t, _, _ in samples)/5
                offsets = [t-start-mean_t for _, t, _, _ in samples]
                slope = sum(u*s[3] for u, s in zip(offsets, samples))/sum(u*u for u in offsets)
                # Only extend a strong, corroborated trend for half a second.
                if slope >= 4.5 and gap_accel >= 4.5 and abs(gap_accel-slope) <= 3:
                    accel = min(slope, gap_accel, 8.)
                    speed = min(closing, recent + accel*(now-middle)/2)
                    if speed > 0:
                        duration = .5
                        remaining = gap - duration*(speed + .5*accel*duration)
                        if remaining > 0:
                            forecast = duration + remaining/(speed+accel*duration)
                        else:
                            forecast = 2*gap/(speed+(speed*speed+2*accel*gap)**.5)
                        if base is not None and forecast < base:
                            return emit("corroborated", forecast)
        return emit("constant_speed" if base is not None else "nonclosing", base)

    return estimate
