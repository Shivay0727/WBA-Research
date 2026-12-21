-- Exploratory offline detector. Uses trailing samples for braking onsets.
WITH previous AS (
    SELECT *,
        ego_speed_mps + range_rate_mps AS lead_speed,
        LAG(time_from_onset_s) OVER timeline AS previous_time,
        LAG(target_id) OVER timeline AS previous_target,
        LAG(in_path) OVER timeline AS previous_in_path
    FROM telemetry
    WINDOW timeline AS (PARTITION BY scenario_id ORDER BY time_from_onset_s)
),
segments AS (
    SELECT *,
        SUM(CASE WHEN target_id = previous_target AND in_path = 1
            AND previous_in_path = 1 AND time_from_onset_s - previous_time <= 0.25
            THEN 0 ELSE 1 END) OVER (
                PARTITION BY scenario_id ORDER BY time_from_onset_s
                ROWS UNBOUNDED PRECEDING
            ) AS segment_id
    FROM previous
),
window_stats AS (
    SELECT *,
        COUNT(*) OVER history AS sample_count,
        MIN(time_from_onset_s) OVER history AS first_time,
        AVG(lead_speed) OVER history AS mean_speed,
        AVG(time_from_onset_s) OVER history AS mean_time,
        AVG(time_from_onset_s * lead_speed) OVER history AS mean_product,
        AVG(time_from_onset_s * time_from_onset_s) OVER history AS mean_time_squared
    FROM segments
    WINDOW history AS (
        PARTITION BY scenario_id, segment_id ORDER BY time_from_onset_s
        RANGE BETWEEN 0.41 PRECEDING AND CURRENT ROW
    )
),
braking_frames AS (
    SELECT *,
        (mean_product - mean_time * mean_speed)
            / NULLIF(mean_time_squared - mean_time * mean_time, 0) AS acceleration
    FROM window_stats
    WHERE in_path = 1 AND sample_count >= 4 AND time_from_onset_s - first_time >= 0.29
),
braking_candidates AS (
    SELECT *,
        LAG(time_from_onset_s) OVER (
            PARTITION BY scenario_id, segment_id ORDER BY time_from_onset_s
        ) AS previous_braking_time
    FROM braking_frames
    WHERE acceleration <= -1.5
),
events AS (
    SELECT scenario_id, time_from_onset_s AS detected_time_s, target_id,
        'lead_braking' AS event_type, acceleration AS lead_acceleration_mps2
    FROM braking_candidates
    WHERE previous_braking_time IS NULL OR time_from_onset_s - previous_braking_time > 0.40

    UNION ALL

    SELECT scenario_id, time_from_onset_s, target_id,
        CASE WHEN time_from_onset_s - previous_time <= 0.15
            THEN 'target_switch' ELSE 'uncertain_target_switch' END, NULL
    FROM segments
    WHERE in_path = 1 AND previous_in_path = 1 AND target_id <> previous_target
        AND time_from_onset_s - previous_time <= 0.65

    UNION ALL

    SELECT scenario_id, MIN(time_from_onset_s), MIN(target_id), 'steady_following_trace', NULL
    FROM segments
    GROUP BY scenario_id
    HAVING MIN(in_path) = 1 AND COUNT(DISTINCT target_id) = 1 AND COUNT(*) >= 10
        AND AVG(ABS(range_rate_mps)) <= 0.40 AND MAX(ABS(range_rate_mps)) <= 1.40
)
SELECT * FROM events
ORDER BY scenario_id, detected_time_s, event_type;
