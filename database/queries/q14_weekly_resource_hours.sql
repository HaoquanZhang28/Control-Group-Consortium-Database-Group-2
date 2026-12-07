-- Weekly resource hours: research sessions vs. operational work.
-- One row per week (weeks start on Monday) that has at least one event.
-- Hours are counted per resource, so an event using two resources counts twice.
SELECT
    date(e.startAt, 'weekday 0', '-6 days') AS week,
    ROUND(SUM(CASE WHEN e.eventType = 'experiment'
                   THEN (strftime('%s', e.endAt) - strftime('%s', e.startAt)) / 3600.0
                   ELSE 0 END), 1) AS research_hours,
    ROUND(SUM(CASE WHEN e.eventType <> 'experiment'
                   THEN (strftime('%s', e.endAt) - strftime('%s', e.startAt)) / 3600.0
                   ELSE 0 END), 1) AS operations_hours
FROM event e
JOIN event_resource er ON er.eventId = e.eventId
WHERE e.eventStatus <> 'cancelled'
  AND e.startAt >= :start
  AND e.startAt < :end
GROUP BY week
ORDER BY week;
