-- This month's customers, largest first, with the month before for comparison.
WITH per_month AS (
    SELECT month, customer, SUM(tonnes) AS tonnes, SUM(teu) AS teu
    FROM lines
    GROUP BY month, customer
)
SELECT RANK() OVER (ORDER BY c.tonnes DESC) AS position,
       c.customer, c.tonnes, c.teu, COALESCE(p.tonnes, 0) AS previous
FROM per_month AS c
LEFT JOIN per_month AS p ON p.customer = c.customer AND p.month = :previous
WHERE c.month = :month
ORDER BY c.tonnes DESC, c.customer;
