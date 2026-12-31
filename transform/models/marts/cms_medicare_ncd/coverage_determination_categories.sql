with determinations as (

    select * from {{ ref('coverage_determinations') }}

),

determination_categories as (

    select * from {{ ref('stg_cms_medicare_ncd__determination_categories') }}

),

benefit_categories as (

    select * from {{ ref('stg_cms_medicare_ncd__benefit_categories') }}

),

final as (

    select
        {{ dbt_utils.generate_surrogate_key([
            'determinations.ncd_id',
            'determination_categories.benefit_category_code'
        ]) }} as determination_category_key,
        determinations.ncd_id,
        determination_categories.benefit_category_code,
        benefit_categories.benefit_category

    from determinations
    -- Joining on the version keeps only the categories of the latest one.
    inner join determination_categories
        on
            determinations.ncd_id = determination_categories.ncd_id
            and determinations.version_number = determination_categories.version_number
    left join benefit_categories
        on determination_categories.benefit_category_code = benefit_categories.benefit_category_code

)

select * from final
