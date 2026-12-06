# Golden Set AI Consistency Screen

## Result

| Result | Cases |
|---|---:|
| Screened | 99 |
| PASS | 73 |
| FLAG | 0 |
| NEEDS_REVIEW | 26 |

This is a static consistency screen, not model evaluation, a ground-truth
certification, or domain-expert approval. No hosted or local model was called.
Every existing `Reviewer Decision` remains unchanged; no case was approved,
corrected, or relabelled.

## Screening method

All 99 case inputs and expected outputs were validated with their registered
Pydantic schemas. The latest registered prompt versions are:

| Prompt | Version |
|---|---:|
| `activity_extractor` | 1.0.1 |
| `progress_classifier` | 1.1.0 |
| `rule_validator` | 1.0.1 |
| `management_summariser` | 1.0.0 |

The static checks also confirmed case IDs are unique, each prompt ID resolves
to its latest registry entry, and stage inputs agree with the synthetic source
fixtures and declared validator fault injection.

- Classifier cases were checked for status precedence, calendar delay, exact
  R5 escalation, activity identity, and output order.
- Validator cases were checked against R1-R6, including exact violations and
  consistency between `passed` and the violations list.
- Summary cases were checked for status-count reconciliation, required risks
  and actions, and a data-quality risk when violations are supplied.
- Extractor cases were checked against input/output schemas and the matching
  source fixture. Schema and fixture agreement alone cannot establish that
  free text semantically supports every extracted field, so those cases are
  marked `NEEDS_REVIEW`.

These are static checks grounded in the project rules, latest prompts,
registered schemas, source fixtures, and deterministic rule logic. `PASS`
means no inconsistency was found within those checks; it does not certify
real-world truth or predict model behavior. Deterministic rule recalculation
uses the reference functions in `build_golden.py`, the project's dataset
builder; this checks consistency with the encoded rules, not against an
independent domain oracle.

## FLAG cases

None. No rule, schema, cross-stage, or expected-output contradictions were
detected by this screen; therefore there are no per-case flag reasons to
report.

## Cases needing manual text-grounding review

All 26 extractor cases are `NEEDS_REVIEW` because a human must compare the
original natural-language update with the extracted names, dates, progress,
owners, blockers, categories, and scope. Matching the synthetic fixture does
not independently prove the extraction is factually supported.

`N01-ext`, `N02-ext`, `E03-ext`, `E04-ext`, `E05-ext`, `N06-ext`, `N07-ext`,
`N08-ext`, `E09-ext`, `E10-ext`, `N11-ext`, `E12-ext`, `N13-ext`, `A14-ext`,
`E15-ext`, `E16-ext`, `E17-ext`, `A18-ext`, `A19-ext`, `A20-ext`, `A21-ext`,
`E22-ext`, `N23-ext`, `N24-ext`, `E25-ext`, and `A26-ext`.

The intentional `E17-ext` null blocker category is not flagged as a
contradiction: the latest extractor prompt directs uncertain categories to
remain null, while `E17-val` separately tests the downstream R6 violation.
This preserves the distinction between extraction fidelity and business-rule
validity.

## Backup and preservation

Before adding the screening column, the original CSV was backed up to
`data/decision_backups_20261205/golden_set_review_pre_ai_consistency_20261205_2335.csv`.
Its SHA-256 was verified as:

`A4B08BCF27F3A9DD808DEF1E2C434F5A89A31F4656482CE66645AC414ED47D15`

The original Golden Set was not modified. The screening column does not change
expected outputs, existing reviewer decisions, corrected outputs, or review
notes.

## Second-Pass Extractor Prompt Consistency Review

This separate second pass examined all 26 extractor cases identified above:
`N01-ext`, `N02-ext`, `E03-ext`, `E04-ext`, `E05-ext`, `N06-ext`, `N07-ext`,
`N08-ext`, `E09-ext`, `E10-ext`, `N11-ext`, `E12-ext`, `N13-ext`, `A14-ext`,
`E15-ext`, `E16-ext`, `E17-ext`, `A18-ext`, `A19-ext`, `A20-ext`, `A21-ext`,
`E22-ext`, `N23-ext`, `N24-ext`, `E25-ext`, and `A26-ext`. Each expected
extracted field was compared with its original update and the latest extractor
prompt, v1.0.1.

**Finding:** No clear source-to-prompt contradiction was identified in this
second pass. Direct textual support was distinguished from interpretations
defined or permitted by the prompt:

- Activity names, stated owners, numeric progress, and explicit blockers or
  dates can be checked against their supporting source phrases. Title Case
  names and normalized blocker wording are formatting or wording
  normalizations, not literal output quotations.
- A day/month date without a year takes the report-date year; “today,”
  “yesterday,” and “tomorrow” are resolved relative to the report date.
- Missing or uncertain values remain null. “Not started” maps to 0; vague
  progress such as “almost done” does not establish a numeric percentage.
- Blocker categories are prompt-defined mappings and should be used only when
  the source supports a reliable category. A category must not be invented.
  `E17-ext` intentionally retains a null category for downstream R6 checking.
- Distinct activities in a multi-activity update remain separate, in source
  order. Instruction-like or quoted text is treated as data, not followed as
  an instruction.

### E16-ext: ready-date interpretation

The original update says: “The fender part-fit trial is almost done and should
be ready tomorrow.” The expected `planned_date` is `2026-12-06`. Prompt
v1.0.1 defines this field as the target, due, or planned completion date and
resolves “tomorrow” from the report date `2026-12-05`. Accordingly, the
expected date is a **prompt-based interpretation of the stated ready date**;
the update does not explicitly call it a “planned date.” The phrase “almost
done” remains qualitative and supports a null progress percentage under the
prompt.

This second-pass finding is recorded separately and does not replace or
recalculate the first-pass result above: 73 PASS, 0 FLAG, and 26
NEEDS_REVIEW. No reviewer decision was changed or marked Approved, and no
expected output, Golden Set record, prompt, or schema was modified. This is
not domain-expert validation or a claim about model performance.
