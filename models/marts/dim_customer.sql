select
    {{ dbt_utils.generate_surrogate_key(['s.customer_id', 's.dbt_valid_from']) }} as customer_key,
    s.customer_id,
    s.first_name,
    s.last_name,
    s.first_name || ' ' || s.last_name as full_name,
    c.gender,
    c.birthday_date,
    c.email,
    s.city,
    s.country,
    s.favourite_brand,
    s.sign_up_date,
    s.dbt_valid_from as valid_from,
    coalesce(s.dbt_valid_to, cast('9999-12-31' as timestamp_ntz)) as valid_to,
    s.dbt_valid_to is null as is_current
from {{ ref('customers_snapshot') }} s
left join {{ ref('stg_customers') }} c
    on s.customer_id = c.customer_id
