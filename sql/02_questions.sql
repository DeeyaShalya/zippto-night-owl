-- Q1
SELECT count(*) AS delivered_orders FROM fact;
-- Q2
SELECT city, round(sum(gmv)-sum(refund),2) AS net_gmv FROM fact WHERE post GROUP BY 1 ORDER BY 2 DESC;
-- Q3
SELECT round(100.0*avg((period='night')::INT),2) AS night_share_pct FROM fact WHERE post;
-- Q4
SELECT period, round(avg(gmv),2) AS aov FROM fact WHERE post GROUP BY 1 ORDER BY 1;
-- Q5
SELECT period, round(100*avg(on_time),2) AS on_time_pct FROM fact WHERE post GROUP BY 1 ORDER BY 1;
-- Q6 (all night store cost is charged, empty store-nights included)
SELECT period, round((sum(net_rev-rider-pack) - CASE WHEN period='night' THEN (SELECT sum(cost) FROM store_night) ELSE 0 END)/count(*),2) AS cm_per_order
FROM fact WHERE post GROUP BY period ORDER BY 1;
-- Q7
WITH s AS (SELECT city, sum(cost) c FROM store_night GROUP BY 1)
SELECT city, round((sum(net_rev-rider-pack)-any_value(s.c))/count(*),2) AS night_cm_per_order
FROM fact JOIN s USING(city) WHERE post AND period='night' GROUP BY city ORDER BY 2;
-- Q8
SELECT round(100.0*avg((n>=2)::INT),2) AS night_repeat_pct, count(*) AS night_customers
FROM (SELECT customer_id, count(*) n FROM fact WHERE post AND period='night' GROUP BY 1);
-- Q9
SELECT period, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM fact WHERE post GROUP BY 1 ORDER BY 1;
-- Q10
SELECT (SELECT count(*) FROM raw)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_raw_rows FROM raw WHERE source_system='legacy_pos';
-- Q12
WITH a AS (SELECT experiment_group grp, count(*) users FROM exp GROUP BY 1),
o AS (SELECT grp, count(*) orders FROM fact WHERE post AND period='night' GROUP BY 1),
r AS (SELECT grp, users, orders, orders*1.0/users AS per_user FROM a JOIN o USING(grp))
SELECT *, round(100*(per_user/(SELECT per_user FROM r WHERE grp='control')-1),2) AS lift_pct FROM r ORDER BY grp;
