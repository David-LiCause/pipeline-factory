with source as (

    select * from {{ source('cms_medicare_ncd', 'src__ncd_pblctn_ref') }}

),

renamed as (

    select
        pblctn_cd as publication_code,
        pblctn_num as publication_number,
        pblctn_title as publication_title

    from source

)

select * from renamed
