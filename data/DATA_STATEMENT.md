# Data Handling Statement

This coursework benchmark uses synthetic BIW (Body-in-White) process-engineering
updates created for this repository. It is not a copy of an organisation's
historical records and contains no real employee, supplier, customer, client,
financial, or confidential information. Names in the examples are fictional.

The schema and the illustrative rules in `../RULES.md` model a daily activity
reporting workflow: activities, owners, planned dates, progress, blockers,
classification, rule validation, and management summaries. The rules are
coursework assumptions, not an approved company standard. The source labels in `my_updates.jsonl` are synthetic facts drafted with
AI assistance and require student review. The expected outputs for
classifier, validator, and summariser cases are generated deterministically
from those labels and the documented rules by `../build_golden.py`. Every
generated input and expected output is validated against its Pydantic schema.

Do not add real organisational updates to the submitted repository. If the
workflow is later adapted to real data, obtain organisational approval and
remove or mask personal and confidential details before any data leaves the
approved environment.
