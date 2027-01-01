with source as (

    select * from {{ source('hugging_face', 'src__models') }}

),

renamed as (

    select
        id as repo_id,
        author,
        pipeline_tag as task,
        library_name,
        gated != 'false' as is_gated,
        likes,
        downloads as downloads_30d,
        downloads_all_time,
        created_at,
        last_modified as last_modified_at

    from source

)

select * from renamed
