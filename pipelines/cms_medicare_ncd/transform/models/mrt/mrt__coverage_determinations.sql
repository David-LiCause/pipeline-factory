with determinations as (

    select * from {{ ref('stg__determinations') }}

),

publications as (

    select * from {{ ref('stg__publications') }}

),

latest_versions as (

    select *
    from determinations
    qualify row_number() over (partition by ncd_id order by version_number desc) = 1

),

final as (

    select
        latest_versions.ncd_id,
        latest_versions.version_number,
        latest_versions.title,
        latest_versions.manual_section,
        publications.publication_title,
        latest_versions.coverage_level_code,
        latest_versions.coverage_level,
        latest_versions.item_description,
        latest_versions.indications_and_limitations,

        -- CMS often only marks a retired policy in its title. For NCD 38, only the text says so.
        (
            regexp_contains(latest_versions.title, r'(?i)\bretired\b')
            or coalesce(latest_versions.termination_date <= current_date(), false)
            or latest_versions.ncd_id = '38'
        ) as is_retired,
        latest_versions.is_under_review,
        latest_versions.version_effective_date,
        latest_versions.implementation_date,
        latest_versions.termination_date,
        latest_versions.last_updated_at

    from latest_versions
    left join publications
        on latest_versions.publication_code = publications.publication_code

)

select * from final
