with models as (

    select * from {{ ref('stg__models') }}

),

datasets as (

    select * from {{ ref('stg__datasets') }}

),

-- A model has one task at most. A dataset lists any number of them as tags.
dataset_tasks as (

    select distinct
        datasets.repo_id,
        regexp_extract(tag, r'^task_categories:(.+)') as task
    from datasets
    cross join unnest(json_value_array(datasets.tags)) as tag
    where regexp_contains(tag, r'^task_categories:(.+)')

),

combined as (

    select
        'model' as repo_type,
        repo_id,
        coalesce(task, 'No task given') as task,
        downloads_30d,
        likes
    from models

    union all

    select
        'dataset' as repo_type,
        datasets.repo_id,
        coalesce(dataset_tasks.task, 'No task given') as task,
        datasets.downloads_30d,
        datasets.likes
    from datasets
    left join dataset_tasks
        on datasets.repo_id = dataset_tasks.repo_id

),

final as (

    select
        {{ dbt_utils.generate_surrogate_key(['repo_type', 'repo_id', 'task']) }} as repo_task_key,
        *

    from combined

)

select * from final
