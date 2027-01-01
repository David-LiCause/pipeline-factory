{# The one dataset a pipeline's models go in: <pipeline>__<dev or prd>. Each project's own
   generate_schema_name calls this, because dbt doesn't look for that macro in packages. #}
{% macro dataset_name() -%}
    {%- do shared.check_prd_allowed() -%}
    {{ project_name ~ '__' ~ target.name }}
{%- endmacro %}


{# Only GitHub Actions running on main may write to prd. Called while dbt reads the project, so it
   stops every command before anything runs. #}
{% macro check_prd_allowed() -%}
    {%- set on_main = env_var('GITHUB_REF', '') == 'refs/heads/main' -%}
    {%- if target.name == 'prd' and not (on_main and env_var('GITHUB_ACTIONS', '') == 'true') -%}
        {%- do exceptions.raise_compiler_error(
            'Refusing to use prd: only GitHub Actions on main can do that.'
        ) -%}
    {%- endif -%}
{%- endmacro %}
