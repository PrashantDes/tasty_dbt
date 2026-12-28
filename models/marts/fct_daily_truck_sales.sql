with orders as (
    select
        order_id,
        truck_id,
        cast(order_ts as date) as order_date,
        order_total
    from {{ ref('stg_orders') }}
),

trucks as (
    select
        truck_id,
        primary_city
    from {{ ref('stg_trucks') }}
)

select
    o.order_date,
    o.truck_id,
    t.primary_city,
    count(o.order_id) as order_count,
    sum(o.order_total) as total_revenue
from orders o
left join trucks t on o.truck_id = t.truck_id
group by
    o.order_date,
    o.truck_id,
    t.primary_city
