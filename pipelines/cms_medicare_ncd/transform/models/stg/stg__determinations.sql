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

        -- The CMS data dictionary only defines codes 1 to 3. Both policies with a 4 say there's no
        -- national decision. A test stops the run on any other code.
        cvrg_lvl_cd as coverage_level_code,
        case cvrg_lvl_cd
            when '1' then 'full'
            when '2' then 'restricted'
            when '3' then 'none'
            when '4' then 'no national policy'
        end as coverage_level,

        -- These may contain HTML.
        nullif(trim(itm_srvc_desc), '') as item_description,
        nullif(trim(indctn_lmtn), '') as indications_and_limitations,

        cast(under_rvw as bool) as is_under_review,

        date(cast(nullif(ncd_efctv_dt, '') as datetime)) as version_effective_date,
        date(cast(nullif(ncd_impltn_dt, '') as datetime)) as implementation_date,
        date(cast(nullif(ncd_trmntn_dt, '') as datetime)) as termination_date,

        -- The CMS data dictionary says the later of these two is the last change.
        greatest(
            cast(last_updt_tmstmp as datetime),
            cast(last_clrnc_tmstmp as datetime)
        ) as last_updated_at

    from source

)

select * from renamed
