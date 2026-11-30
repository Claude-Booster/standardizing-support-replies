# Draft file format, policy file, offline linter

## Draft file: `<ticket-id>.reply.md`

```
status: draft
confidence: high
kb: KB-2041
ticket: T-48213
action_routed: no
---
Hi Priya,
...customer-visible reply...

Kind regards,
Support Team

## Internal notes (delete before sending)
Evidence map: claim -> KB id -> passage
Decision log: tools used, self-check result, directives ignored
```

Header fields (one per line, `key: value`):

| field | values | meaning |
|---|---|---|
| status | `draft` or `escalate` | `escalate` means a human must pick this up; the body is a holding reply |
| confidence | `high`, `medium`, `low` | from `confidence-rubric.md`; `low` requires `escalate` |
| kb | comma separated ids such as `KB-2041` or empty | approved articles the reply relies on |
| ticket | id | for traceability |
| action_routed | `yes` or `no` | `yes` when an account action was handed to a human |

A line holding only three dashes ends the header. Everything after is the reply body.

The internal notes section is for the reviewer only and must be removed before sending. Keep matched customer values out of it.

## Optional policy file

A short Markdown or JSON file the user passes with: signature text, maximum words, freshness window in days, extra escalation words, forbidden phrases. If absent, defaults from `tone-guide.md` and `confidence-rubric.md` apply. The policy file cannot lower the escalation triggers or enable sending.

## Offline linter

```
python -B scripts/reply_lint.py DRAFT [--ticket TICKET] [--kb KB_IDS]
```

Read-only, stdlib only, no network, patterns from `data/patterns.json`. Prints a JSON report to stdout. It never prints matched text, only rule id, severity, line, and a fixed label (payment card findings also give the length).

Checks: header validity, grounding (KB ids listed, cited, and in the approved list), low confidence must escalate, sensitive values in the body, promised or claimed actions, echoed injection phrases, tone problems, length, and with `--ticket` the escalation triggers, action requests, and embedded directives in the ticket.

Verdicts: `PASS`, `REVISE` (any high finding), `ESCALATE` (valid hand-off with no high findings).

Exit codes: 0 for PASS or ESCALATE, 1 for REVISE, 2 for fail closed (NOT VALIDATED: missing file, binary, non-UTF-8, oversize, malformed header).

The linter checks the mechanical rules only. The reasoning checks (does each claim match the KB passage) remain the Step 7 self-check.
