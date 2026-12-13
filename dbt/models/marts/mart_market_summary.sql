-- Market view for the dashboard: postings by snapshot, country and role family.
select
    f.snapshot_date,
    c.country,
    f.role_family,
    count(*)                                             as postings,
    count(distinct f.company)                            as companies,
    count(*) filter (where f.is_senior_title)            as senior_postings,
    round(100.0 * count(*) filter (where f.is_senior_title) / count(*), 1) as pct_senior,
    count(*) filter (where f.is_new_in_snapshot)         as new_postings
from {{ ref('fct_job_postings') }} f
join {{ ref('fct_posting_countries') }} c using (snapshot_date, source, company, job_id)
group by 1, 2, 3
