-- Every company key already decided, with how many lines it has had (other months only).
SELECT country, key, customer, COUNT(*) AS lines
FROM lines
WHERE month <> :month
GROUP BY country, key, customer;
