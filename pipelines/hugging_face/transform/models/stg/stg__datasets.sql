with source as (

    select * from {{ source('hugging_face', 'src__datasets') }}

),

renamed as (

    select
        id as repo_id,
        author,
        -- Datasets list their tasks as tags. This is the first, and int__repo_tasks has them all.
        (
            select regexp_extract(tag, r'^task_categories:(.+)')
            from unnest(json_value_array(source.tags)) as tag with offset as position
            where starts_with(tag, 'task_categories:')
            order by position
            limit 1
        ) as task,
        tags,
        gated != 'false' as is_gated,
        likes,
        downloads as downloads_30d,
        downloads_all_time,
        created_at,
        last_modified as last_modified_at

    from source

)

select * from renamed
