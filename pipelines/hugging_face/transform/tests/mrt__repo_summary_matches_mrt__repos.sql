-- Every model counts once in the summary, so the totals for models must equal those in mrt__repos.
-- Datasets count once per task, so their totals can only be the same or higher. Returns a row for
-- each type that's wrong.
with summary as (

    select
        repo_type,
        sum(repo_count) as repo_count,
        sum(downloads_30d) as downloads_30d,
        sum(likes) as likes
    from {{ ref('mrt__repo_summary') }}
    group by repo_type

),

repos as (

    select
        repo_type,
        count(*) as repo_count,
        sum(downloads_30d) as downloads_30d,
        sum(likes) as likes
    from {{ ref('mrt__repos') }}
    where repo_type != 'space'
    group by repo_type

)

select
    repos.repo_type,
    repos.repo_count,
    summary.repo_count as summary_repo_count
from repos
left join summary
    on repos.repo_type = summary.repo_type
where
    summary.repo_type is null
    or summary.repo_count < repos.repo_count
    or summary.downloads_30d < repos.downloads_30d
    or summary.likes < repos.likes
    or (
        repos.repo_type = 'model'
        and (
            summary.repo_count != repos.repo_count
            or summary.downloads_30d != repos.downloads_30d
            or summary.likes != repos.likes
        )
    )
