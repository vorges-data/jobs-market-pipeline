-- Grain: one row per posting per snapshot_date.
with postings as (
    select * from {{ ref('stg_job_postings') }}
),

roles as (
    select * from {{ ref('int_postings_roles') }}
),

first_seen as (
    select source, company, job_id, min(snapshot_date) as first_seen_date
    from postings
    group by 1, 2, 3
)

select
    {{ dbt_utils.generate_surrogate_key(['p.snapshot_date', 'p.source', 'p.company', 'p.job_id']) }} as posting_snapshot_key,
    p.snapshot_date,
    p.source,
    p.company,
    p.job_id,
    p.title,
    p.location,
    p.department,
    p.employment_type,
    p.is_remote,
    p.is_senior_title,
    r.role_family,
    r.role_family in ({{ "'" ~ var('target_role_families') | join("','") ~ "'" }}) as is_target_role,
    f.first_seen_date,
    p.snapshot_date = f.first_seen_date as is_new_in_snapshot,
    date_diff('day', f.first_seen_date, p.snapshot_date) as days_open,
    p.published_at,
    p.url
from postings p
join roles r using (snapshot_date, source, company, job_id)
join first_seen f using (source, company, job_id)
