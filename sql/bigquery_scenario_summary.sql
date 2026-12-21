-- Run in BigQuery with the default dataset set to the WBA analytics dataset.
-- scenario_scorecard is the gold Parquet export loaded into a native table.
SELECT
  result,
  COUNT(*) AS scenarios,
  COUNT(lead_time_s) AS scenarios_with_lead_time,
  AVG(lead_time_s) AS mean_lead_time_s
FROM scenario_scorecard
GROUP BY result
ORDER BY result;
