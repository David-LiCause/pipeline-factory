{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='nct_id',
        on_schema_change='fail'
    )
}}

with trials as (

    select * from {{ ref('stg_clinicaltrials_gov__trials') }}

    {% if is_incremental() %}
        -- Only trials written since the last build. Update dates would miss late changes.
        where dlt_load_id > (select coalesce(max(this.dlt_load_id), '0') from {{ this }} as this)
    {% endif %}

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
        last_updated_at,
        dlt_load_id

    from trials

)

select * from final
