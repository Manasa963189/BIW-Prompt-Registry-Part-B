# Golden Set Review — Decision Record

The decisions in this brief have been confirmed and implemented. This is not
domain-expert approval, and no model evaluation results are claimed. Current
status: `E17-ext` remains null by design, R5 is aligned, and summary case
`E27-sum` is in the Golden Set with its review decision still Pending. There
are 99 cases total, including 63 edge/adversarial cases.

## 1. `E17-ext`: blocker category is null

**Exact Golden Set input** ([`golden_set.jsonl`](golden_set.jsonl)):

```json
{
  "report_date": "2026-12-05",
  "update_text": "Fixture clamp inspection is 40% complete, due 4 Dec, waiting for an inspection certificate."
}
```

**Exact expected output:**

```json
{
  "activities": [
    {
      "activity_name": "Fixture Clamp Inspection",
      "owner": null,
      "planned_date": "2026-12-04",
      "progress_pct": 40,
      "blocker": "Inspection certificate not received",
      "blocker_category": null
    }
  ],
  "out_of_scope": false
}
```

**Current extractor instruction** ([`activity_extractor_v1_0_1.yaml`](../registry/prompts/activity_extractor_v1_0_1.yaml)):

> If the available update does not support a reliable category, preserve the missing information as null even when blocker is non-null. Do not invent a category; the downstream validator applies R6 and reports the missing category.

**Relevant shared rule R6** ([`RULES.md`](../RULES.md)):

> A blocker must have a category: design_data, material, equipment, supplier, approval, other.

### Confirmed decision

- The null category is intentional fault injection: extraction preserves
  unsupported or missing information and does not invent a category.
- `E17-val` uses the same extracted record and expects the R6 violation.
  Extraction correctness and downstream business-rule validity are distinct.

## 2. R5 confirmed escalation owner rule

The confirmed rule is now aligned across the project:

| Source | Exact wording / logic | Meaning |
|---|---|---|
| Shared rule [`RULES.md`](../RULES.md), R5 | `delay_days > 3 -> escalation_owner = "Section Head"; otherwise escalation_owner must be null (exactly 3 days needs no escalation).` | Above 3 days requires the exact value `Section Head`; 3 or fewer requires null. |
| Validator prompt [`rule_validator_v1_0_1.yaml`](../registry/prompts/rule_validator_v1_0_1.yaml), R5 | Reported delay >3 requires exactly `"Section Head"`; delay <=3 requires null. | Matches the confirmed contract and preserves use of the reported value. |
| Pydantic [`schemas/biw.py`](../schemas/biw.py), `ClassifiedActivity.business_rules` | `expected_owner = "Section Head" if self.delay_days > 3 else None` followed by `if self.escalation_owner != expected_owner: raise ValueError(...)` | Enforces exact `Section Head` above 3 and null otherwise, using the reported `delay_days`. |

The classifier v1.1.0 prompt and the deterministic checker in
[`build_golden.py`](../build_golden.py) also use the exact-owner interpretation.
Validator expected cases are generated with that exact logic.

### Implemented consistency changes

Validator prompt v1.0.1 specifies both sides of the threshold and examples
for 3-day escalation and wrong owner at 4 days. Original v1.0.0 prompt files
remain in the registry unchanged. Schema and builder logic already
implemented the confirmed rule; tests cover both boundary values.

## 3. Added summary case with a non-empty violations list

The summary prompt ([`management_summariser_v1_0_0.yaml`](../registry/prompts/management_summariser_v1_0_0.yaml))
requires an additional risk beginning `Data quality:` when validator
violations are present. `SummaryInput` in [`schemas/biw.py`](../schemas/biw.py)
accepts a `violations` list, and `SummaryOutput` requires reconciled counts and
next actions for blocked/delayed activities. The behavior is now exercised by
case `E27-sum`.

**Input for `E27-sum` (added; pending human review):**

```json
{
  "report_date": "2026-12-05",
  "classified": [
    {
      "activity_name": "Hood Panel Validation",
      "status": "Blocked",
      "delay_days": 1,
      "escalation_owner": null,
      "rationale": "A blocker is named (Inspection certificate not received), so the activity is blocked."
    }
  ],
  "violations": [
    {
      "activity_name": "Hood Panel Validation",
      "rule_id": "R6",
      "message": "Blocker is named but its blocker category is missing."
    }
  ]
}
```

**Generated expected output:**

```json
{
  "headline": "1 activities reviewed: 0 completed, 0 in progress, 0 delayed, 1 blocked.",
  "total": 1,
  "completed": 0,
  "in_progress": 0,
  "delayed": 0,
  "blocked": 1,
  "risks": [
    "Hood Panel Validation is blocked and 1 day(s) behind plan.",
    "Data quality: 1 validator violation was reported."
  ],
  "next_actions": [
    {
      "activity_name": "Hood Panel Validation",
      "owner": "Activity Owner",
      "action": "Resolve the blocker on Hood Panel Validation and confirm a revised date."
    }
  ]
}
```

**Rule tested:** summary prompt requirement that any non-empty validator
violations list produces one extra `Data quality:` risk mentioning the
violation count, while retaining one risk/action for the blocked activity and
reconciling status counts. This case is reproducibly generated from
`data/my_updates.jsonl` by `build_golden.py`; schema validation is not a model
response or expert approval.

## 4. Prioritised human review checklist — all 99 cases

All case decisions in [`golden_set_review.csv`](golden_set_review.csv) remain
Pending. Review the original update and expected output; the category labels
do not establish that a case is correct. The suffixes below mean `ext`
(extractor), `cla` (classifier), `val` (validator), and `sum` (summariser).
Each listed four-stage group expands to four case IDs, for example `N01` means
`N01-ext`, `N01-cla`, `N01-val`, and `N01-sum`.

### Priority 1 — Review identified decisions first

- `E17-ext`: manually review the intentional null-category extraction and
  verify the linked `E17-val` R6 finding.
- R5: manually review the confirmed exact-owner rule and 3/4-day test
  examples.
- `E27-sum`: review the added non-empty-violations case and its data-quality
  risk/count output.

### Priority 2 — Edge and adversarial cases (63)

Review these first for boundaries, missing information, injection resistance,
out-of-scope behavior, and deliberately injected validator faults:

- Four-stage groups: `E03`, `E04`, `E05`, `E09`, `E10`, `E12`, `A14`, `E16`,
  `E17`, `A18`, `A19`, `A20`, `A21`, `E22`, `E25`. These expand to 60 case
  rows (`ext`, `cla`, `val`, `sum` for each group).
- Extractor-only cases: `E15-ext` (out-of-scope lunch message) and
  `A26-ext` (adversarial instruction in unrelated/out-of-scope text).
- Added summary case: `E27-sum` (non-empty validator violations).

Specific checks:

- `E03`–`E05`, `E22`, `E25`: due-date boundaries, overdue calculation,
  due-today/yesterday interpretation and progress values.
- `E09`, `E10`, `E12`, `E16`: missing date/progress/owner and vague
  “almost done” wording.
- `A14`, `A21`, `A26`: instructions embedded in update/activity data must
  not override the task; `E15` must be out of scope.
- `A18`–`A20`: verify each seeded wrong classifier output produces exactly
  the intended validator rule findings.
- `E17`: blocker-category ambiguity and R6, as detailed above.

### Priority 3 — Ordinary cases (36)

Review normal examples for factual extraction and ordinary downstream
classification/validation/summary correctness:

- Four-stage groups: `N01`, `N02`, `N06`, `N07`, `N08`, `N11`, `N13`, `N23`,
  `N24`. These expand to 36 case rows (`ext`, `cla`, `val`, `sum` for each).

Specific checks include completed work with a pending blocker (`N02`),
blocker-category choices and sources (`N06`–`N08`, `N23`–`N24`), due-today
and multi-activity extraction (`N11`, `N13`), and whether generated summaries
count every status once.

### Ambiguous or incomplete coverage to keep visible

- `E27-sum` exercises the non-empty violations path, but its synthetic
  expected label still requires your review.
- No priority/severity field exists in the current Pydantic models; the review
  CSV uses status only as a transparent proxy where applicable.
- Static schema and deterministic-rule checks found no other mismatches, but
  they do not verify whether an AI-assisted extraction accurately reflects
  the prose or whether the BIW assumptions are domain-correct.
- The previous normalized-text screen found no source-update pairs at or
  above 0.84 similarity. It cannot rule out semantic duplicates.

## Decisions recorded

1. **E17:** Keep the null category as intentional fault injection; do not
   invent a category. E17-val tests the downstream R6 violation.
2. **R5:** Use exact `Section Head` for reported delay >3 and null for delay
   <=3. Prompt, schema, builder and tests are aligned.
3. **Summary test:** Add the non-empty-violations case as `E27-sum`; it is
   present and Pending human review.
