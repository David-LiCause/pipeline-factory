with trials as (

    select * from {{ ref('stg__trials') }}

),

conditions as (

    select * from {{ ref('stg__conditions') }}

),

-- "Antisepsis" and "aseptic" are about keeping things clean, so they don't count.
sepsis_conditions as (

    select distinct trial_dlt_id
    from conditions
    where regexp_contains(condition_name, r'(?i)(^|[^ai])(sepsis|septic)')

),

final as (

    select
        trials.nct_id,
        trials.title,
        (
            regexp_contains(trials.title, r'(?i)(^|[^ai])(sepsis|septic)')
            or sepsis_conditions.trial_dlt_id is not null
        ) as mentions_sepsis,
        trials.overall_status,

        -- Many completion dates have only a month, so a trial stays open until that month ends.
        (
            trials.overall_status in (
                'NOT_YET_RECRUITING',
                'RECRUITING',
                'ENROLLING_BY_INVITATION',
                'ACTIVE_NOT_RECRUITING'
            )
            and coalesce(last_day(trials.completion_date) >= current_date(), true)
        ) as is_open,
        trials.why_stopped,
        trials.study_type,
        trials.enrollment_count,
        trials.enrollment_type,
        trials.lead_sponsor,
        trials.lead_sponsor_class,
        trials.has_results,
        trials.start_date,
        trials.primary_completion_date,
        trials.completion_date,
        trials.first_posted_date,
        trials.last_updated_at

    from trials
    left join sepsis_conditions
        on trials.dlt_id = sepsis_conditions.trial_dlt_id

)

select * from final
