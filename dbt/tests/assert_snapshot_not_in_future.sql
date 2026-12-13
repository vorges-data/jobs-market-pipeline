select * from {{ ref('fct_job_postings') }}
where snapshot_date > current_date
