with source as (

    select * from {{ source('cms_medicare_ncd', 'src__ncd_bnft_ctgry_ref') }}

),

renamed as (

    select
        bnft_ctgry_cd as benefit_category_code,
        bnft_ctgry_desc as benefit_category

    from source

)

select * from renamed
