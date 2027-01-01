with monthly_orders as (
    select
        cast(date_trunc('month', order_date) as date) as order_month,
        truck_key,
        count(distinct order_date) as active_operating_days,
        count(distinct location_key) as distinct_locations_served,
        count(distinct order_id) as order_count,
        count(distinct customer_id) as unique_loyalty_customers,
        sum(order_total) as gross_order_revenue,
        round(avg(order_total), 2) as avg_order_value,
        round(avg(coalesce(discount_pct, 0)), 4) as avg_discount_pct
    from {{ ref('fct_orders') }}
    group by 1, 2
),

monthly_items as (
    select
        cast(date_trunc('month', order_date) as date) as order_month,
        truck_key,
        sum(quantity) as units_sold,
        sum(line_revenue) as total_line_revenue,
        sum(cost_of_goods) as total_cogs,
        sum(gross_profit) as total_gross_profit
    from {{ ref('fct_order_items') }}
    group by 1, 2
),

trucks as (
    select
        truck_key,
        truck_id,
        primary_city,
        region,
        country,
        franchise_flag,
        ev_flag,
        truck_opening_date
    from {{ ref('dim_truck') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['o.truck_key', 'o.order_month']) }} as truck_month_key,
    o.order_month,
    t.truck_key,
    t.truck_id,
    t.primary_city,
    t.region,
    t.country,
    case when t.ev_flag = 1 then 'EV' else 'ICE' end as fleet_powertrain,
    case when t.franchise_flag = 1 then 'Franchise' else 'Corporate' end as ownership_model,
    t.truck_opening_date,
    datediff('month', t.truck_opening_date, o.order_month) as truck_age_months,
    o.active_operating_days,
    o.distinct_locations_served,
    o.order_count,
    o.unique_loyalty_customers,
    coalesce(i.units_sold, 0) as units_sold,
    o.gross_order_revenue,
    coalesce(i.total_line_revenue, 0) as total_line_revenue,
    coalesce(i.total_cogs, 0) as total_cogs,
    coalesce(i.total_gross_profit, 0) as total_gross_profit,
    {{ margin_pct('coalesce(i.total_line_revenue, 0)', 'coalesce(i.total_cogs, 0)') }} as gross_margin_pct,
    o.avg_order_value,
    round(o.gross_order_revenue / nullif(o.active_operating_days, 0), 2) as avg_daily_revenue,
    o.avg_discount_pct
from monthly_orders o
inner join trucks t
    on o.truck_key = t.truck_key
left join monthly_items i
    on
        o.order_month = i.order_month
        and o.truck_key = i.truck_key
