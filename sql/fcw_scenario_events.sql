-- Detect events from frame order and signal values. Scenario IDs group frames.
WITH ordered AS (
    SELECT
        *,
        LAG(time_from_onset_s) OVER timeline AS previous_time_s,
        LAG(target_id) OVER timeline AS previous_target_id,
        LAG(in_path) OVER timeline AS previous_in_path,
        LAG(range_rate_mps + ego_speed_mps) OVER timeline AS previous_lead_speed_mps
    FROM telemetry
    WINDOW timeline AS (
        PARTITION BY scenario_id ORDER BY time_from_onset_s
    )
),
signals AS (
    SELECT
        *,
        CASE
            WHEN in_path = 1 AND previous_in_path = 1
                AND target_id = previous_target_id
                AND time_from_onset_s - previous_time_s BETWEEN 0.01 AND 0.15
            THEN (ego_speed_mps + range_rate_mps - previous_lead_speed_mps)
                / (time_from_onset_s - previous_time_s)
        END AS lead_acceleration_mps2,
        CASE
            WHEN in_path = 1 AND previous_in_path = 1
                AND target_id <> previous_target_id
                AND time_from_onset_s - previous_time_s BETWEEN 0.01 AND 0.15
            THEN 1 ELSE 0
        END AS target_switched
    FROM ordered
),
flags AS (
    SELECT
        *,
        CASE WHEN lead_acceleration_mps2 <= -1.5 THEN 1 ELSE 0 END AS lead_braking
    FROM signals
),
transitions AS (
    SELECT
        *,
        LAG(lead_braking, 1, 0) OVER (
            PARTITION BY scenario_id ORDER BY time_from_onset_s
        ) AS was_braking
    FROM flags
),
events AS (
    SELECT scenario_id, time_from_onset_s AS detected_time_s, target_id,
        'lead_braking' AS event_type, lead_acceleration_mps2
    FROM transitions
    WHERE lead_braking = 1 AND was_braking = 0

    UNION ALL

    SELECT scenario_id, time_from_onset_s, target_id,
        'target_switch', NULL
    FROM transitions
    WHERE target_switched = 1

    UNION ALL

    SELECT scenario_id, MIN(time_from_onset_s), MIN(target_id),
        'steady_following_trace', NULL
    FROM transitions
    GROUP BY scenario_id
    HAVING MIN(in_path) = 1 AND COUNT(DISTINCT target_id) = 1
        AND MAX(ABS(range_rate_mps)) <= 0.05
        AND COUNT(lead_acceleration_mps2) = COUNT(*) - 1
        AND MAX(ABS(lead_acceleration_mps2)) <= 0.1
)
SELECT * FROM events
ORDER BY scenario_id, detected_time_s, event_type;
