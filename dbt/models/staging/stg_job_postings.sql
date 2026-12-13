-- One row per posting per snapshot. Cleans text and removes duplicates the APIs occasionally return.
with source as (
    select * from {{ source('raw', 'job_postings') }}
),

deduped as (
    select
        *,
        row_number() over (
            partition by snapshot_date, source, company, job_id
            order by loaded_at desc
        ) as rn
    from source
)

select
    snapshot_date,
    source,
    lower(trim(company))                         as company,
    job_id,
    trim(title)                                  as title,
    lower(trim(title))                           as title_lower,
    nullif(trim(location), '')                   as location,
    lower(coalesce(nullif(trim(location), ''), '')) as location_lower,
    nullif(trim(department), '')                 as department,
    employment_type,
    workplace_type,
    coalesce(is_remote, lower(coalesce(workplace_type, '')) = 'remote') as is_remote,
    published_at,
    updated_at,
    url,
    regexp_matches(lower(title), '\b(senior|sr\.?|lead|staff|principal|head of|director|vp|manager)\b') as is_senior_title
from deduped
where rn = 1
  and title is not null
