-- Zippto Night Owl (DuckDB). Run from repo root with CSVs in raw/:  duckdb < zippto_night_owl.sql
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('raw/orders.csv', header=true,
  types={'created_at':'VARCHAR'});
CREATE OR REPLACE TABLE stores AS SELECT * FROM 'raw/stores.csv';
CREATE OR REPLACE TABLE exp AS SELECT * FROM 'raw/experiment_assignment.csv';
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM 'raw/cost_rider_by_hour.csv';

-- timezone (legacy_pos is UTC) and city spelling
CREATE OR REPLACE TABLE std AS
SELECT * EXCLUDE(city, created_at),
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'blr' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP)
    + CASE WHEN source_system='legacy_pos' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts_ist
FROM raw;

-- one row per order_id + status (refund ids carry a -R suffix)
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM std QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system)=1;
CREATE OR REPLACE TABLE notest AS SELECT * FROM dedup WHERE NOT is_test;

-- refunds are attributed to the ORIGINAL order's time, not the refund row's time (+6h)
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund
FROM notest WHERE status='REFUNDED' GROUP BY 1;

CREATE OR REPLACE TABLE base AS
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.ts_ist, hour(o.ts_ist) AS hr,
  CASE WHEN hour(o.ts_ist)<4 THEN 'night' ELSE 'day' END AS period,
  o.ts_ist >= TIMESTAMP '2026-09-28' AS post,
  date_trunc('week', o.ts_ist)::DATE AS week, e.experiment_group AS grp,
  o.gmv, o.discount, o.delivery_fee, coalesce(r.refund,0) AS refund,
  (o.delivered_minutes<=o.promised_minutes)::INT AS on_time,
  (0.22*(o.gmv-o.discount)+o.delivery_fee)::DOUBLE AS net_rev, c.rider_cost_per_order::DOUBLE AS rider, 7.0::DOUBLE AS pack
FROM notest o LEFT JOIN refunds r USING(order_id) JOIN exp e USING(customer_id)
JOIN rider_cost c ON c.hour=hour(o.ts_ist) WHERE o.status='DELIVERED';

-- every night-enabled store x every night since launch, including empty ones
CREATE OR REPLACE TABLE store_night AS
SELECT s.store_id, s.city, d::DATE AS night, 2300.0::DOUBLE AS cost, count(b.order_id) AS orders
FROM stores s CROSS JOIN range(TIMESTAMP '2026-09-28', TIMESTAMP '2026-11-23', INTERVAL 1 DAY) t(d)
LEFT JOIN base b ON b.store_id=s.store_id AND b.period='night' AND b.ts_ist::DATE=d::DATE
WHERE s.night_enabled GROUP BY ALL;

-- per-order store cost (cost sheet: spread over that store-night's orders)
CREATE OR REPLACE TABLE fact AS
SELECT b.*, coalesce(n.cost/n.orders,0) AS store_cost,
  net_rev-rider-pack-coalesce(n.cost/n.orders,0) AS cm
FROM base b LEFT JOIN store_night n
  ON b.period='night' AND n.store_id=b.store_id AND n.night=b.ts_ist::DATE;

-- Data quality counts
SELECT 'raw' AS step, count(*) AS rows FROM raw UNION ALL SELECT 'after dedup', count(*) FROM dedup UNION ALL SELECT 'after test removal', count(*) FROM notest;
SELECT count(*) AS noncanonical_city_rows FROM raw WHERE city NOT IN ('Mumbai','Bengaluru','Gurugram','Hyderabad');
SELECT count(*) AS test_rows FROM raw WHERE is_test;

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
