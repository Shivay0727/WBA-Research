-- Inputs: telemetry and reference_outcomes, with seconds and SI units.
WITH ordered AS (
    SELECT
        *,
        LAG(in_path) OVER scenario_time AS previous_in_path,
        LAG(gap_m) OVER scenario_time AS previous_gap_m,
        LAG(target_id) OVER scenario_time AS previous_target_id,
        LAG(range_rate_mps) OVER scenario_time AS previous_range_rate_mps,
        LAG(time_from_onset_s) OVER scenario_time AS previous_time_s
    FROM telemetry
    WINDOW scenario_time AS (
        PARTITION BY scenario_id ORDER BY time_from_onset_s
    )
),
features AS (
    SELECT
        *,
        CASE
            WHEN in_path = 1 AND gap_m > 0 AND range_rate_mps < 0
            THEN gap_m / -range_rate_mps
        END AS ttc_s,
        CASE
            WHEN in_path = 1 AND previous_in_path = 1
                AND gap_m > 0 AND previous_gap_m > 0
                AND target_id = previous_target_id
                AND time_from_onset_s - previous_time_s > 0
                AND time_from_onset_s - previous_time_s <= 0.15
            THEN (previous_range_rate_mps - range_rate_mps)
                / (time_from_onset_s - previous_time_s)
        END AS closing_acceleration_mps2
    FROM ordered
),
event_summary AS (
    SELECT
        scenario_id,
        MIN(CASE
            WHEN ttc_s <= 3.0 AND time_from_onset_s BETWEEN 0 AND 8
            THEN time_from_onset_s
        END) AS candidate_warning_time_s,
        MAX(CASE WHEN ttc_s <= 3.0 AND time_from_onset_s < 0 THEN 1 ELSE 0 END)
            AS pre_onset_warning,
        COUNT(closing_acceleration_mps2) AS acceleration_samples
    FROM features
    GROUP BY scenario_id
),
joined AS (
    SELECT
        reference.scenario_id,
        CASE WHEN reference.reference_contact_s <= 8
            THEN reference.reference_contact_s END AS reference_contact_s,
        CASE WHEN reference.reference_contact_s > 8
            OR reference.reference_contact_s IS NULL
            OR summary.candidate_warning_time_s < reference.reference_contact_s
            THEN summary.candidate_warning_time_s END AS warning_time_s,
        COALESCE(summary.pre_onset_warning, 0) AS pre_onset_warning,
        COALESCE(summary.acceleration_samples, 0) AS acceleration_samples
    FROM reference_outcomes AS reference
    LEFT JOIN event_summary AS summary USING (scenario_id)
),
scored AS (
    SELECT *, reference_contact_s - warning_time_s AS lead_time_s
    FROM joined
)
SELECT
    scenario_id,
    warning_time_s,
    reference_contact_s,
    lead_time_s,
    CASE
        WHEN scenario_id = 'cut_in' THEN 'separate check'
        WHEN reference_contact_s IS NULL AND warning_time_s IS NULL THEN 'no false warning'
        WHEN reference_contact_s IS NULL THEN 'false warning'
        WHEN warning_time_s IS NULL THEN 'missed'
        WHEN lead_time_s >= 1.5 THEN 'timely'
        ELSE 'late'
    END AS result,
    pre_onset_warning,
    acceleration_samples
FROM scored
ORDER BY scenario_id;
