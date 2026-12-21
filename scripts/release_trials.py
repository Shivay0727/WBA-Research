"""Paired development comparisons and a frozen, separately seeded confirmation suite."""
import csv
from collections import Counter
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng

from deadline_acceleration import deadline_estimator, trend_estimator, limited_estimator, guarded_estimator, balanced_estimator
from benchmark_acceleration import trials
from confirmed_acceleration import corroborated_estimator
from evaluate_fcw_delivery import delivered_rows
from evaluate_fcw_holdout import BrakePulse
from generate_fcw_sample import Scenario
from persistent_acceleration import persistent_estimator
from score_fcw_sample import SAMPLE, constant_speed_ttc, replay, score
from validate_fcw_baselines import fresh_sample


def additional_trials(start=8000, stop=8500, suite="randomized"):
    # Each seed supplies one sustained and one transient maneuver.
    for seed in range(start, stop):
        r = simulation_rng(seed)
        gap, a, pulse = r.uniform(10,24), r.uniform(3,8), r.uniform(.25,.95)
        delay, sd = r.choice((0,.1,.2)), r.choice((.02,.08))
        for case in (Scenario("sustained",gap,a),
                     BrakePulse("pulse",gap,pulse_s=pulse,pulse_acceleration=a)):
            yield suite, case, .35, sd, seed, "none", (), delay


def main():
    SAMPLE.mkdir(exist_ok=True, parents=True)
    counts = Counter()
    suites = [*trials(), *additional_trials(), *additional_trials(17000,18000,"exploratory"),
              *additional_trials(27000,29500,"confirmation")]
    rules = [("constant_speed", None), ("corroborated", corroborated_estimator),
             ("persistent", persistent_estimator), ("balanced", balanced_estimator)]
    diagnostics = [("deadline", deadline_estimator), ("trend", trend_estimator),
                   ("limited", limited_estimator), ("guarded", guarded_estimator)]
    with (SAMPLE/"release_trials.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["suite","trial","seed","delay_s","method","scenario_id","warning_time_s",
                         "reference_contact_s","lead_time_s","result","pre_onset_warning","source"])
        for trial, (suite, case, noise, gap_sd, seed, _, dropped, delay) in enumerate(suites):
            rows, ref = fresh_sample(case, noise, seed, dropped)
            rng = simulation_rng(seed+50000)
            if gap_sd:
                for row in rows:
                    row["gap_m"] += rng.gauss(0,gap_sd)
            for method, factory in (rules if suite == "confirmation" else rules + diagnostics):
                sources, log = [], {}
                estimate = factory(sources.append) if factory else constant_speed_ttc

                def record(row):
                    value = estimate(row)
                    log[row["available_time_s"]] = sources[-1] if sources else method
                    return value

                result, = score(ref, *replay(delivered_rows(rows,delay), record))
                writer.writerow([suite,trial,seed,delay,method,*result,log.get(result[1],"")])
                counts[suite,method,result[4]] += 1
    print("Release trial rows",sum(counts.values()))


if __name__ == "__main__":
    main()
