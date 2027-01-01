{# Some dates have only a year and month, like 2024-05. Use the first of the month for those. #}
{% macro partial_date(column) -%}
    cast(if(length({{ column }}) = 7, {{ column }} || '-01', {{ column }}) as date)
{%- endmacro %}
