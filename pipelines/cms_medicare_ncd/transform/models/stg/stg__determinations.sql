with source as (

    select * from {{ source('cms_medicare_ncd', 'src__ncd_trkg') }}

),

renamed as (

    select
        {{ dbt_utils.generate_surrogate_key(['ncd_id', 'ncd_vrsn_num']) }}
            as determination_version_key,
        ncd_id,
        cast(ncd_vrsn_num as int64) as version_number,
        ncd_mnl_sect as manual_section,
        ncd_mnl_sect_title as title,
        pblctn_cd as publication_code,

        -- Codes 1 to 3 are defined in the CMS data dictionary.
        cvrg_lvl_cd as coverage_level_code,
        case cvrg_lvl_cd
            when '1' then 'full'
            when '2' then 'restricted'
            when '3' then 'none'
            else 'undocumented'
        end as coverage_level,

        -- These may contain HTML.
        nullif(trim(itm_srvc_desc), '') as item_description,
        nullif(trim(indctn_lmtn), '') as indications_and_limitations,

        cast(under_rvw as bool) as is_under_review,

        date(cast(nullif(ncd_efctv_dt, '') as datetime)) as effective_date,
        date(cast(nullif(ncd_impltn_dt, '') as datetime)) as implementation_date,
        date(cast(nullif(ncd_trmntn_dt, '') as datetime)) as termination_date

    from source

)

select * from renamed
