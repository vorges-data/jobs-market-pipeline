-- Classify each posting into a role family using the ordered rules in seeds/role_rules.csv.
with postings as (
    select * from {{ ref('stg_job_postings') }}
),

matched as (
    select
        p.snapshot_date, p.source, p.company, p.job_id,
        r.role_family,
        row_number() over (
            partition by p.snapshot_date, p.source, p.company, p.job_id
            order by r.priority
        ) as rn
    from postings p
    join {{ ref('role_rules') }} r
      on regexp_matches(p.title_lower, r.pattern)
)

select
    p.snapshot_date, p.source, p.company, p.job_id,
    coalesce(m.role_family, 'other') as role_family
from postings p
left join matched m
  on m.snapshot_date = p.snapshot_date and m.source = p.source
 and m.company = p.company and m.job_id = p.job_id and m.rn = 1
