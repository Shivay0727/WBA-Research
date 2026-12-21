"""Paired FCW experiments. Never pass future labels into the estimator."""
import csv
from collections import Counter
if __package__:
    from .local_runtime import simulation_rng
else:
    from local_runtime import simulation_rng

from compare_fcw_baselines import acceleration_aware_estimator
from confirmed_acceleration import corroborated_estimator
from evaluate_fcw_delivery import delivered_rows
from evaluate_fcw_holdout import BrakePulse, holdout_cases
from generate_fcw_sample import Scenario, pilot_scenarios
from score_fcw_sample import SAMPLE, constant_speed_ttc, replay, score
from validate_fcw_baselines import development_scenarios, fresh_sample, DROPOUTS, NOISE_LEVELS, SEEDS


def trials():
    for case in pilot_scenarios():
        for delay in (0., .1, .2, .3):
            yield "pilot", case, 0., 0., 0, "none", (), delay
    for suite, cases, noise_levels, seeds, patterns in [
        ("development", development_scenarios(), NOISE_LEVELS, SEEDS, DROPOUTS),
        ("prior_holdout", holdout_cases(), (0., .2, .45, .7), (601,702,803,904,1005),
         {"none": (), "staggered": (3,6,7), "early_gap": (1,2,3)})]:
        for case in cases:
            for noise in noise_levels:
                for seed in seeds if noise else seeds[:1]:
                    for pattern, dropped in patterns.items():
                        yield suite, case, noise, 0., seed, pattern, dropped, 0.
    # Separate stress test includes strong transient braking without reference contact.
    for case in (Scenario("hard", 13, 6.5), Scenario("moderate", 22, 3.5),
                 Scenario("tight", 10.5, 6), Scenario("steady", 13),
                 BrakePulse("hard_pulse", 13, pulse_s=.5, pulse_acceleration=6.5),
                 BrakePulse("mild_pulse", 15, pulse_s=.8, pulse_acceleration=3)):
        for seed in range(3100,3150):
            for gap_noise in (0., .03, .1):
                yield "stress", case, .3, gap_noise, seed, "none", (), 0.


def main():
    SAMPLE.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    with (SAMPLE/"acceleration_review.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["suite","rate_sd_mps","gap_sd_m","seed","dropout","delay_s","method",
                         "scenario_id","warning_time_s","reference_contact_s","lead_time_s",
                         "result","pre_onset_warning","source"])
        for suite, case, noise, gap_sd, seed, pattern, dropped, delay in trials():
            rows, ref = fresh_sample(case, noise, seed, dropped)
            rng = simulation_rng(seed+50000)
            if gap_sd:
                for row in rows:
                    row["gap_m"] += rng.gauss(0, gap_sd)
            for name in ("constant_speed","bounded","corroborated"):
                sources = []
                estimator = {"constant_speed":constant_speed_ttc,
                             "bounded":acceleration_aware_estimator(5,.5,sources.append),
                             "corroborated":corroborated_estimator(sources.append)}[name]
                log = {}
                def record(row):
                    value = estimator(row)
                    log[row["available_time_s"]] = sources[-1] if sources else name
                    return value
                warnings, premature = replay(delivered_rows(rows,delay),record)
                result, = score(ref,warnings,premature)
                writer.writerow([suite,noise,gap_sd,seed,pattern,delay,name,*result,log.get(result[1],"")])
                counts[suite,name,result[4]] += 1
    print("FCW comparison rows", sum(counts.values()))


if __name__ == "__main__":
    main()
