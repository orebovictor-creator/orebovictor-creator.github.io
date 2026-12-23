-- "Went quiet": shipped in at least two of the three months before, nothing this month.
-- "New": first time ever this month.
WITH recent AS (
    SELECT customer, SUM(tonnes) / 3.0 AS tonnes, MAX(month) AS last_month
    FROM lines
    WHERE month >= :three_back AND month < :month
    GROUP BY customer
    HAVING COUNT(DISTINCT month) >= 2
),
current AS (
    SELECT customer, SUM(tonnes) AS tonnes FROM lines WHERE month = :month GROUP BY customer
),
earlier AS (
    SELECT DISTINCT customer FROM lines WHERE month < :month
)
SELECT 'Went quiet' AS status, customer, tonnes, last_month
FROM recent
WHERE customer NOT IN (SELECT customer FROM current)
UNION ALL
SELECT 'New', customer, tonnes, :month
FROM current
WHERE customer NOT IN (SELECT customer FROM earlier)
  AND EXISTS (SELECT 1 FROM earlier)
ORDER BY status, tonnes DESC;
