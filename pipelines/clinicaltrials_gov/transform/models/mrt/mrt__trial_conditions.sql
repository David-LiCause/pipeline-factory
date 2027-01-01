with trials as (

    select * from {{ ref('stg__trials') }}

),

conditions as (

    select * from {{ ref('stg__conditions') }}

),

final as (

    select
        {{ dbt_utils.generate_surrogate_key(['trials.nct_id', 'conditions.condition_name']) }}
            as trial_condition_key,
        trials.nct_id,
        conditions.condition_name

    from conditions
    inner join trials
        on conditions.trial_dlt_id = trials.dlt_id

)

select * from final
