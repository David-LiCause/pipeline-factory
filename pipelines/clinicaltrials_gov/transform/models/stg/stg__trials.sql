with source as (

    select * from {{ source('clinicaltrials_gov', 'src__studies') }}

),

renamed as (

    select
        nct_id,
        _dlt_id as dlt_id,
        _dlt_load_id as dlt_load_id,

        protocol_section__identification_module__brief_title as title,
        protocol_section__status_module__overall_status as overall_status,
        protocol_section__status_module__why_stopped as why_stopped,
        protocol_section__design_module__study_type as study_type,
        protocol_section__design_module__enrollment_info__count as enrollment_count,
        protocol_section__design_module__enrollment_info__type as enrollment_type,
        protocol_section__sponsor_collaborators_module__lead_sponsor__name as lead_sponsor,
        protocol_section__sponsor_collaborators_module__lead_sponsor__class as lead_sponsor_class,
        has_results,

        {{ shared.partial_date('protocol_section__status_module__start_date_struct__date') }}
            as start_date,
        {{ shared.partial_date(
            'protocol_section__status_module__primary_completion_date_struct__date'
        ) }}
            as primary_completion_date,
        {{ shared.partial_date('protocol_section__status_module__completion_date_struct__date') }}
            as completion_date,
        cast(protocol_section__status_module__study_first_post_date_struct__date as date)
            as first_posted_date,

        -- The source only gives a date. The snapshot needs a timestamp, so this is midnight UTC.
        cast(last_update_post_date as timestamp) as last_updated_at

    from source

)

select * from renamed
