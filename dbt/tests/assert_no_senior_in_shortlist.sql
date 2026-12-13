-- The shortlist must never contain senior/staff/lead titles.
select * from {{ ref('mart_shortlist') }}
where regexp_matches(lower(title), '\b(senior|sr\.?|lead|staff|principal|director|head of|vp|manager)\b')
