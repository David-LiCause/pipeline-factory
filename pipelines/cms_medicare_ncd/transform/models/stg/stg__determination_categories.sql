with source as (

    select * from {{ source('cms_medicare_ncd', 'src__ncd_trkg_bnft_xref') }}

),

renamed as (

    select
        {{ dbt_utils.generate_surrogate_key(['ncd_id', 'ncd_vrsn_num', 'bnft_ctgry_cd']) }}
            as determination_version_category_key,
        ncd_id,
        cast(ncd_vrsn_num as int64) as version_number,
        bnft_ctgry_cd as benefit_category_code

    from source

)

select * from renamed
