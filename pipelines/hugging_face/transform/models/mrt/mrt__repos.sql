with models as (

    select * from {{ ref('stg__models') }}

),

datasets as (

    select * from {{ ref('stg__datasets') }}

),

spaces as (

    select * from {{ ref('stg__spaces') }}

),

combined as (

    select
        'model' as repo_type,
        repo_id,
        author,
        coalesce(task, 'No task given') as task,
        likes,
        downloads_30d,
        downloads_all_time,
        created_at,
        last_modified_at
    from models

    union all

    select
        'dataset' as repo_type,
        repo_id,
        author,
        coalesce(task, 'No task given') as task,
        likes,
        downloads_30d,
        downloads_all_time,
        created_at,
        last_modified_at
    from datasets

    union all

    -- Spaces never have a task or download counts, so theirs stay empty.
    select
        'space' as repo_type,
        repo_id,
        author,
        cast(null as string) as task,
        likes,
        cast(null as int64) as downloads_30d,
        cast(null as int64) as downloads_all_time,
        created_at,
        last_modified_at
    from spaces

),

final as (

    select
        {{ dbt_utils.generate_surrogate_key(['repo_type', 'repo_id']) }} as repo_key,
        *

    from combined

)

select * from final
