{% macro drop_pr_schema(schema_name) %}
    {% if not schema_name.upper().startswith('CI_PR_') %}
        {{ exceptions.raise_compiler_error("Refusing to drop non-CI schema: " ~ schema_name) }}
    {% endif %}
    {% set sql %}
        drop schema if exists {{ target.database }}.{{ schema_name }} cascade
    {% endset %}
    {% do run_query(sql) %}
    {{ log("Dropped ephemeral CI schema: " ~ target.database ~ "." ~ schema_name, info=True) }}
{% endmacro %}
