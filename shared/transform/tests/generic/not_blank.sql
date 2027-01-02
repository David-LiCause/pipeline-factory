{# Fails for text that is empty or only spaces, but not for nulls. Use: data_tests: [shared.not_blank] #}
{% test not_blank(model, column_name) %}
select {{ column_name }}
from {{ model }}
where trim({{ column_name }}) = ''
{% endtest %}
