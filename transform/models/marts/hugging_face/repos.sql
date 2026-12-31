with models as (

    select * from {{ ref('stg_hugging_face__models') }}

),

datasets as (

    select * from {{ ref('stg_hugging_face__datasets') }}

),

spaces as (

    select * from {{ ref('stg_hugging_face__spaces') }}

),

combined as (

    select
        'model' as repo_type,
        repo_id,
        author,
        task,
        likes,
        downloads,
        downloads_all_time,
        created_at,
        last_modified_at
    from models

    union all

    select
        'dataset' as repo_type,
        repo_id,
        author,
        task,
        likes,
        downloads,
        downloads_all_time,
        created_at,
        last_modified_at
    from datasets

    union all

    -- Spaces have no task or download counts.
    select
        'space' as repo_type,
        repo_id,
        author,
        cast(null as string) as task,
        likes,
        cast(null as int64) as downloads,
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
