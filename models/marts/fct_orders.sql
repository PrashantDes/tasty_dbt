{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='merge',
    cluster_by=['order_date', 'truck_key'],
    on_schema_change='append_new_columns',
    tags=['daily']
) }}

with orders as (
    select * from {{ ref('stg_orders') }}
    {% if is_incremental() %}
        where order_ts > (select dateadd(day, -3, max(order_ts)) from {{ this }})
    {% endif %}
),

items as (
    select
        order_id,
        count(*) as item_count,
        sum(quantity) as total_quantity
    from {{ ref('stg_order_items') }}
    {% if is_incremental() %}
        where order_id in (select order_id from orders)
    {% endif %}
    group by order_id
),

customers as (
    select * from {{ ref('dim_customer') }}
),

trucks as (
    select * from {{ ref('dim_truck') }}
),

locations as (
    select * from {{ ref('dim_location') }}
)

select
    o.order_id,
    o.order_date,
    o.order_ts,
    t.truck_key,
    c.customer_key,
    l.location_key,
    o.customer_id,
    o.order_channel,
    t.primary_city as truck_city,
    l.city as order_location_city,
    l.region as order_location_region,
    c.city as customer_city_at_order,
    o.order_amount,
    o.order_total,
    cast(o.order_discount_amount / nullif(o.order_amount, 0) as float) as discount_pct,
    i.item_count,
    i.total_quantity
from orders o
left join items i
    on o.order_id = i.order_id
left join trucks t
    on o.truck_id = t.truck_id
left join locations l
    on o.location_id = l.location_id
left join customers c
    on
        o.customer_id = c.customer_id
        and o.order_ts >= c.valid_from
        and o.order_ts < c.valid_to
