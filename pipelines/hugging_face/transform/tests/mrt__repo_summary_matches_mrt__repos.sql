-- The summary's totals must equal those of the repos table. Returns a row if they don't.
with summary as (

    select
        sum(repo_count) as repo_count,
        sum(downloads) as downloads,
        sum(likes) as likes
    from {{ ref('mrt__repo_summary') }}

),

repos as (

    select
        count(*) as repo_count,
        sum(downloads) as downloads,
        sum(likes) as likes
    from {{ ref('mrt__repos') }}

)

select
    summary.repo_count as summary_repo_count,
    repos.repo_count
from summary
cross join repos
where
    summary.repo_count != repos.repo_count
    or summary.downloads != repos.downloads
    or summary.likes != repos.likes
