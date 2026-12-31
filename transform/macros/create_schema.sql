{# dbt creates missing datasets by default. Here, only Terraform creates them. #}
{% macro create_schema(relation) -%}
    {%- do exceptions.raise_compiler_error(
        'The dataset ' ~ relation.schema ~ ' does not exist. Add it in infrastructure/bigquery.tf.'
    ) -%}
{%- endmacro %}
