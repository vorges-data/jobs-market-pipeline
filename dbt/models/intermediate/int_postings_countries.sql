-- A posting can list several locations; this model has one row per posting x country.
-- Longest alias wins per country, so "Munich, Germany" yields a single Germany row.
with postings as (
    select snapshot_date, source, company, job_id, location_lower
    from {{ ref('stg_job_postings') }}
),

hits as (
    select distinct
        p.snapshot_date, p.source, p.company, p.job_id, a.country
    from postings p
    join {{ ref('country_aliases') }} a
      on regexp_matches(p.location_lower, '\b' || a.token || '\b')
)

select * from hits
union all
select p.snapshot_date, p.source, p.company, p.job_id, 'Unknown' as country
from postings p
where not exists (
    select 1 from hits h
    where h.snapshot_date = p.snapshot_date and h.source = p.source
      and h.company = p.company and h.job_id = p.job_id
)
