with source as (

    select *
    from {{ source('clinicaltrials_gov', 'src__studies__protocol_section__conditions_module__conditions') }} -- noqa: LT05

),

renamed as (

    select
        _dlt_id as dlt_id,
        _dlt_parent_id as trial_dlt_id,
        value as condition_name

    from source

)

select * from renamed
