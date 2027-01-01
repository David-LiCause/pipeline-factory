with source as (

    select * from {{ source('hugging_face', 'src__datasets') }}

),

renamed as (

    select
        id as repo_id,
        author,
        -- Datasets list their tasks as tags. About 1 in 10 has several, so keep the first.
        (
            select regexp_extract(tag, r'^task_categories:(.+)')
            from unnest(json_value_array(source.tags)) as tag with offset as position
            where starts_with(tag, 'task_categories:')
            order by position
            limit 1
        ) as task,
        gated != 'false' as is_gated,
        likes,
        downloads,
        downloads_all_time,
        created_at,
        last_modified as last_modified_at

    from source

)

select * from renamed
