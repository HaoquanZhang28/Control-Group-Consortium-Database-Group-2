-- Weekly cost: realized charges (finalized, with adjustments) and the
-- forecast for planned events (latest estimate per event and rate).
-- Uses the same rules as q07_project_costs, bucketed by the event's week.
WITH
    realized AS (
        SELECT
            date(e.startAt, 'weekday 0', '-6 days') AS week,
            SUM(u.quantity * r.unitPrice
                + COALESCE((SELECT SUM(a.amount) FROM adjustment a WHERE a.chargeId = c.chargeId), 0)
            ) AS amount
        FROM charge c
        JOIN usage_record u ON u.usageId = c.usageId
        JOIN rate r ON r.rateId = c.rateId
        JOIN event e ON e.eventId = u.eventId
        WHERE c.state = 'finalized'
          AND e.experimentId IS NOT NULL
          AND e.startAt >= :start AND e.startAt < :end
        GROUP BY week
    ),
    forecast AS (
        SELECT
            date(e.startAt, 'weekday 0', '-6 days') AS week,
            SUM(est.quantity * r.unitPrice) AS amount
        FROM estimate est
        JOIN rate r ON r.rateId = est.rateId
        JOIN event e ON e.eventId = est.eventId
        WHERE e.eventStatus = 'planned'
          AND e.experimentId IS NOT NULL
          AND e.startAt >= :start AND e.startAt < :end
          AND est.estimationTime = (
              SELECT MAX(newer.estimationTime) FROM estimate newer
              WHERE newer.eventId = est.eventId AND newer.rateId = est.rateId)
        GROUP BY week
    ),
    weeks AS (
        SELECT week FROM realized UNION SELECT week FROM forecast
    )
SELECT
    w.week,
    COALESCE(rz.amount, 0) AS realized_amount,
    COALESCE(fc.amount, 0) AS forecast_amount
FROM weeks w
LEFT JOIN realized rz ON rz.week = w.week
LEFT JOIN forecast fc ON fc.week = w.week
ORDER BY w.week;
