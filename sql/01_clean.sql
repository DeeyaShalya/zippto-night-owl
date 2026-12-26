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
