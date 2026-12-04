# The Jenkins jobs' `config.xml` comes from templates that escape every value

[jenkins-job-templates] (follows record 0068)

## Context

Each job's `config.xml` — the multibranch job, the local job, the orchestrator, the nightly check — written as a
Python f-string escapes each value by hand, and a value that is forgotten reaches the XML as markup: the nightly
check's description held the workspace's name unescaped, so a name with `&` or `<` wrote a file Jenkins cannot
read.

## Decision

The four files are templates in `aisland/templates/jenkins/` (package data), rendered by `ci.jenkins_job_config.render_job` in
a Jinja environment with `autoescape=True`, `StrictUndefined` and `keep_trailing_newline`. Jinja's own braces are
kept: the templates are XML, and the pipeline scripts with their `${…}` and `{{` are VALUES, never template text.
Every value is escaped by the environment's `finalize` (`_xml_text`), XML's escape of `&`, `<` and `>`, and marked
`Markup` so autoescape does not escape it again; autoescape's own escape would also have turned every quote of a
script into `&#39;` or `&#34;`, changing every job's bytes. Values go into element text only, never an attribute.

## Consequences

A value holding `&`, `<`, quotes, `${x}`, `{{`, `{%` or `]]>` renders as valid XML. `markupsafe` is a declared
dependency (jinja2 brings it). `tests/test_jenkins_job_templates.py` renders every template with hostile values and
reads each back through ElementTree.

## Example

```python
from aisland.ci.jenkins_job_config import nightly_check_config

nightly_check_config("R&D <lab>")
# … <description>Reports the nightly runs of R&amp;D &lt;lab&gt;.local each weekday morning.</description> …
```

## What you may change

The templates' XML, and a job's values. Never escape a value before handing it to `render_job` (it would be escaped
twice), never mark one `|safe`, and never put a value in an attribute without escaping its quotes.

---

[The architecture and every decision](../architecture.md#the-decisions)
