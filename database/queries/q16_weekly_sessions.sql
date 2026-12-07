-- Weekly experiment sessions by status.
SELECT
    date(e.startAt, 'weekday 0', '-6 days') AS week,
    SUM(e.eventStatus = 'completed') AS completed_sessions,
    SUM(e.eventStatus = 'planned') AS planned_sessions,
    SUM(e.eventStatus = 'cancelled') AS cancelled_sessions
FROM event e
WHERE e.eventType = 'experiment'
  AND e.startAt >= :start
  AND e.startAt < :end
GROUP BY week
ORDER BY week;
