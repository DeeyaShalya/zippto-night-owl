# Answer table

## Q1
```
 delivered_orders
           316981
```
```sql
-- Q1
SELECT count(*) AS delivered_orders FROM fact;
```

## Q2
```
     city     net_gmv
Bengaluru 32123771.74
   Mumbai 29164027.49
 Gurugram 17017372.66
Hyderabad 16815852.52
```
```sql
-- Q2
SELECT city, round(sum(gmv)-sum(refund),2) AS net_gmv FROM fact WHERE post GROUP BY 1 ORDER BY 2 DESC;
```

## Q3
```
 night_share_pct
           16.89
```
```sql
-- Q3
SELECT round(100.0*avg((period='night')::INT),2) AS night_share_pct FROM fact WHERE post;
```

## Q4
```
period    aov
   day 575.30
 night 475.08
```
```sql
-- Q4
SELECT period, round(avg(gmv),2) AS aov FROM fact WHERE post GROUP BY 1 ORDER BY 1;
```

## Q5
```
period  on_time_pct
   day        66.58
 night        80.31
```
```sql
-- Q5
SELECT period, round(100*avg(on_time),2) AS on_time_pct FROM fact WHERE post GROUP BY 1 ORDER BY 1;
```

## Q6 (all night store cost is charged, empty store-nights included)
```
period  cm_per_order
   day         97.17
 night        -21.52
```
```sql
-- Q6 (all night store cost is charged, empty store-nights included)
SELECT period, round((sum(net_rev-rider-pack) - CASE WHEN period='night' THEN (SELECT sum(cost) FROM store_night) ELSE 0 END)/count(*),2) AS cm_per_order
FROM fact WHERE post GROUP BY period ORDER BY 1;
```

## Q7
```
     city  night_cm_per_order
Hyderabad              -52.14
 Gurugram              -50.65
   Mumbai               -9.41
Bengaluru               -1.77
```
```sql
-- Q7
WITH s AS (SELECT city, sum(cost) c FROM store_night GROUP BY 1)
SELECT city, round((sum(net_rev-rider-pack)-any_value(s.c))/count(*),2) AS night_cm_per_order
FROM fact JOIN s USING(city) WHERE post AND period='night' GROUP BY city ORDER BY 2;
```

## Q8
```
 night_repeat_pct  night_customers
            85.72             8968
```
```sql
-- Q8
SELECT round(100.0*avg((n>=2)::INT),2) AS night_repeat_pct, count(*) AS night_customers
FROM (SELECT customer_id, count(*) n FROM fact WHERE post AND period='night' GROUP BY 1);
```

## Q9
```
period  refund_rate_pct
   day            1.810
 night            2.719
```
```sql
-- Q9
SELECT period, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM fact WHERE post GROUP BY 1 ORDER BY 1;
```

## Q10
```
 duplicate_rows_removed
                   3702
```
```sql
-- Q10
SELECT (SELECT count(*) FROM raw)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

## Q11
```
 utc_raw_rows
       102224
```
```sql
-- Q11
SELECT count(*) AS utc_raw_rows FROM raw WHERE source_system='legacy_pos';
```

## Q12
```
          grp  users  orders  per_user  lift_pct
      control  20902   13589  0.650129      0.00
free_delivery  21098   15754  0.746706     14.85
```
```sql
-- Q12
WITH a AS (SELECT experiment_group grp, count(*) users FROM exp GROUP BY 1),
o AS (SELECT grp, count(*) orders FROM fact WHERE post AND period='night' GROUP BY 1),
r AS (SELECT grp, users, orders, orders*1.0/users AS per_user FROM a JOIN o USING(grp))
SELECT *, round(100*(per_user/(SELECT per_user FROM r WHERE grp='control')-1),2) AS lift_pct FROM r ORDER BY grp;
```