with dataset_bounds as (
    select max(order_date) as as_of_date
    from {{ ref('fct_orders') }}
),

current_customers as (
    select
        customer_key,
        customer_id,
        full_name,
        gender,
        city,
        country,
        favourite_brand,
        sign_up_date
    from {{ ref('dim_customer') }}
    where is_current = true
),

customer_orders as (
    select
        customer_id,
        min(order_date) as first_order_date,
        max(order_date) as last_order_date,
        count(distinct order_id) as lifetime_orders,
        sum(total_quantity) as lifetime_items,
        sum(order_total) as lifetime_revenue,
        round(avg(order_total), 2) as avg_order_value,
        round(avg(coalesce(discount_pct, 0)), 4) as avg_discount_pct
    from {{ ref('fct_orders') }}
    where customer_id is not null
    group by customer_id
),

channel_counts as (
    select
        customer_id,
        order_channel,
        count(*) as channel_order_count,
        row_number() over (
            partition by customer_id
            order by count(*) desc, order_channel asc
        ) as channel_rank
    from {{ ref('fct_orders') }}
    where customer_id is not null
    group by customer_id, order_channel
),

preferred_channels as (
    select
        customer_id,
        order_channel as preferred_channel
    from channel_counts
    where channel_rank = 1
),

rfm_base as (
    select
        c.customer_key,
        c.customer_id,
        c.full_name,
        c.gender,
        c.city,
        c.country,
        c.favourite_brand,
        c.sign_up_date,
        b.as_of_date,
        o.first_order_date,
        o.last_order_date,
        datediff('day', o.last_order_date, b.as_of_date) as recency_days,
        coalesce(o.lifetime_orders, 0) as lifetime_orders,
        coalesce(o.lifetime_items, 0) as lifetime_items,
        coalesce(o.lifetime_revenue, 0) as lifetime_revenue,
        coalesce(o.avg_order_value, 0) as avg_order_value,
        coalesce(o.avg_discount_pct, 0) as avg_discount_pct,
        p.preferred_channel
    from current_customers c
    cross join dataset_bounds b
    left join customer_orders o
        on c.customer_id = o.customer_id
    left join preferred_channels p
        on c.customer_id = p.customer_id
),

rfm_scored as (
    select
        *,
        case
            when lifetime_orders = 0 then null
            else ntile(5) over (
                partition by case when lifetime_orders > 0 then 1 else 0 end
                order by recency_days desc
            )
        end as r_score,
        case
            when lifetime_orders = 0 then null
            else ntile(5) over (
                partition by case when lifetime_orders > 0 then 1 else 0 end
                order by lifetime_orders asc
            )
        end as f_score,
        case
            when lifetime_orders = 0 then null
            else ntile(5) over (
                partition by case when lifetime_orders > 0 then 1 else 0 end
                order by lifetime_revenue asc
            )
        end as m_score
    from rfm_base
)

select
    customer_key,
    customer_id,
    full_name,
    gender,
    city,
    country,
    favourite_brand,
    sign_up_date,
    as_of_date,
    first_order_date,
    last_order_date,
    recency_days,
    lifetime_orders,
    lifetime_items,
    lifetime_revenue,
    avg_order_value,
    avg_discount_pct,
    preferred_channel,
    r_score,
    f_score,
    m_score,
    r_score + f_score + m_score as rfm_score,
    case
        when lifetime_orders = 0 then 'No Orders'
        when r_score >= 4 and f_score >= 4 and m_score >= 4 then 'Champions'
        when r_score >= 3 and f_score >= 3 then 'Loyal'
        when r_score >= 4 and f_score <= 2 then 'Potential Loyalist'
        when r_score <= 2 and f_score >= 3 then 'At Risk'
        else 'Hibernating'
    end as customer_segment
from rfm_scored
