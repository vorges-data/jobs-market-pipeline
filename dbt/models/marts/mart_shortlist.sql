-- Actionable output: latest snapshot, target countries and roles, not senior, ranked by fit.
with latest as (
    select max(snapshot_date) as d from {{ ref('fct_job_postings') }}
)

select
    f.company, f.title, f.role_family, c.country, f.location, f.is_remote,
    f.first_seen_date, f.days_open, f.url,
    case f.role_family
        when 'ai_engineering' then 3 when 'machine_learning' then 3
        when 'data_engineering' then 2 when 'data_science' then 2 else 1 end as fit_score
from {{ ref('fct_job_postings') }} f
join {{ ref('fct_posting_countries') }} c using (snapshot_date, source, company, job_id)
join latest on f.snapshot_date = latest.d
where f.is_target_role
  and c.is_target_country
  and not f.is_senior_title
order by fit_score desc, f.first_seen_date desc, f.company
