select
    company,
    max(source) as source,
    min(snapshot_date) as first_seen_date,
    max(snapshot_date) as last_seen_date,
    count(*) filter (where snapshot_date = (select max(snapshot_date) from {{ ref('fct_job_postings') }})) as open_postings_latest,
    count(distinct job_id) as postings_ever_seen
from {{ ref('fct_job_postings') }}
group by company
