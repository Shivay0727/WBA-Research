SELECT scenario, COUNT(*) AS total,
       SUM(screen = 'unscored') AS unscored,
       SUM(screen = 'both') AS both,
       SUM(screen = 'ML only') AS ml_only,
       SUM(screen = 'TTC only') AS ttc_only,
       SUM(screen = 'neither') AS neither
FROM events
GROUP BY scenario
ORDER BY scenario;
