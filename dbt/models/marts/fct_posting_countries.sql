-- Grain: posting x country x snapshot_date (a posting listed in 2 countries appears twice).
select
    c.snapshot_date, c.source, c.company, c.job_id, c.country,
    c.country in ({{ "'" ~ var('target_countries') | join("','") ~ "'" }}) as is_target_country
from {{ ref('int_postings_countries') }} c
