-- What the snapshot saves about a trial: only facts from the source. dlt's IDs change on every
-- load, and is_open depends on today's date, so neither can be here.
with trials as (

    select * from {{ ref('stg__trials') }}

),

final as (

    select
        nct_id,
        title,
        overall_status,
        why_stopped,
        study_type,
        enrollment_count,
        enrollment_type,
        lead_sponsor,
        lead_sponsor_class,
        has_results,
        start_date,
        primary_completion_date,
        completion_date,
        first_posted_date,
        last_updated_at

    from trials

)

select * from final
