{{ config(
    materialized='incremental',
    unique_key='order_detail_id',
    incremental_strategy='merge',
    cluster_by=['order_date', 'brand_category'],
    on_schema_change='sync_all_columns',
    tags=['daily']
) }}

with orders as (
    select
        order_id,
        order_date,
        truck_key,
        customer_key,
        location_key
    from {{ ref('fct_orders') }}
    {% if is_incremental() %}
        where order_date >= (select dateadd(day, -3, max(order_date)) from {{ this }})
    {% endif %}
),

priced_items as (
    select *
    from {{ ref('int_order_items_priced') }}
    {% if is_incremental() %}
        where order_id in (select order_id from orders)
    {% endif %}
),

menu as (
    select
        menu_item_id,
        menu_item_key,
        brand_category
    from {{ ref('dim_menu') }}
)

select
    p.order_detail_id,
    p.order_id,
    o.order_date,
    o.truck_key,
    o.customer_key,
    o.location_key,
    m.menu_item_key,
    m.brand_category,
    p.quantity,
    p.price as line_revenue,
    p.cost_of_goods,
    p.gross_profit,
    p.margin_pct
from priced_items p
inner join orders o
    on p.order_id = o.order_id
inner join menu m
    on p.menu_item_id = m.menu_item_id
