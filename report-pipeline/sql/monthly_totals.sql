SELECT month, country, SUM(tonnes) AS tonnes, SUM(teu) AS teu
FROM lines
WHERE month <= :month
GROUP BY month, country
ORDER BY month, country;
