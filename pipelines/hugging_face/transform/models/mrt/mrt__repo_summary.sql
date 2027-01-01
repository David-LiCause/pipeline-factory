with repo_tasks as (

    select * from {{ ref('int__repo_tasks') }}

),

final as (

    select
        {{ dbt_utils.generate_surrogate_key(['repo_type', 'task']) }} as repo_summary_key,
        repo_type,
        task,
        count(*) as repo_count,
        sum(downloads_30d) as downloads_30d,
        sum(likes) as likes

    from repo_tasks
    group by repo_type, task

)

select * from final
