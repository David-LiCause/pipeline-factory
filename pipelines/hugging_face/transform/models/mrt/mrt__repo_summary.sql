with repos as (

    select * from {{ ref('mrt__repos') }}

),

final as (

    select
        {{ dbt_utils.generate_surrogate_key(['repo_type', 'task']) }} as repo_summary_key,
        repo_type,
        task,
        count(*) as repo_count,
        sum(downloads) as downloads,
        sum(likes) as likes

    from repos
    group by repo_type, task

)

select * from final
