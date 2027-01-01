select
    {{ dbt_utils.generate_surrogate_key(['l.location_id']) }} as location_key,
    l.location_id,
    l.location as location_name,
    l.city,
    l.region,
    l.country
from {{ ref('stg_locations') }} l
