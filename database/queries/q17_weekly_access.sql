-- Weekly access attempts, granted vs. denied.
SELECT
    date(al.occurredAt, 'weekday 0', '-6 days') AS week,
    SUM(al.result = 'granted') AS granted,
    SUM(al.result = 'denied') AS denied
FROM access_log al
WHERE al.occurredAt >= :start
  AND al.occurredAt < :end
GROUP BY week
ORDER BY week;
