-- SQLite. Every disagreement stays in the denominator even when observation ends.
SELECT site, period, screen,
       COUNT(*) AS events,
       COUNT(min_gap_m) AS complete,
       COUNT(*) - COUNT(min_gap_m) AS incomplete,
       ROUND(AVG(CASE WHEN ego_delta_mps < 0 THEN 1.0
                      WHEN ego_delta_mps IS NOT NULL THEN 0.0 END), 4) AS fraction_slower_at_3s,
       ROUND(AVG(min_gap_m), 3) AS mean_min_gap_m
FROM decelerations
GROUP BY site, period, screen
ORDER BY site, period, screen;
