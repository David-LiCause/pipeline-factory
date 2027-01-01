-- Warns if fewer policies are retired than on January 1, 2027 (42). Most are only found by the word
-- "RETIRED" in the title, which CMS could stop using.
{{ config(severity='warn') }}

select countif(is_retired) as retired_policies
from {{ ref('mrt__coverage_determinations') }}
having countif(is_retired) < 42
