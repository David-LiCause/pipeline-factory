{# Use the dataset named in dbt_project.yml, plus _dev in dev. By default dbt would add a prefix. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- do check_prod_allowed() -%}
    {%- set schema_name = custom_schema_name or target.schema -%}
    {{ schema_name ~ dev_suffix() }}
{%- endmacro %}


{% macro dev_suffix() -%}
    {{ '' if target.name == 'prod' else '_dev' }}
{%- endmacro %}


{# Only GitHub Actions running on main may write to prod. Called while dbt reads the project, so it
   stops every command before anything runs. #}
{% macro check_prod_allowed() -%}
    {%- set on_main = env_var('GITHUB_REF', '') == 'refs/heads/main' -%}
    {%- if target.name == 'prod' and not (on_main and env_var('GITHUB_ACTIONS', '') == 'true') -%}
        {%- do exceptions.raise_compiler_error(
            'Refusing to use prod: only GitHub Actions on main can do that.'
        ) -%}
    {%- endif -%}
{%- endmacro %}
