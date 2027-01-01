with source as (

    select * from {{ source('hugging_face', 'src__spaces') }}

),

renamed as (

    select
        id as repo_id,
        author,
        sdk,
        likes,
        created_at,
        last_modified as last_modified_at

    from source

)

select * from renamed
