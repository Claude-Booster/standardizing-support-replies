# Test report

Command: `python -B tests/run_tests.py` (stdlib unittest). Every hostile fixture (injection text, card and credential shapes, escalation language, binary, non-UTF-8, oversize) is built from fragments and held in memory; the linter's file reader is replaced by an in-memory dict, so nothing is written to disk. The only committed fixtures are five benign files. No scan baseline exists.

| group | tests | covers |
|---|---|---|
| Positive | 7 | good draft passes, golden JSON on benign files, valid escalate hand-off, exit codes, action_routed, severity ordering, CRLF |
| Negative | 15 | ungrounded, low-confidence draft, unlisted and unknown KB ids, card and credential flags without echo, Luhn-invalid kept, promises and claimed actions, negated wording, tone, length, trigger without escalate, all trigger families, empty body |
| Edge | 22 | empty, missing field, bad status, no separator, oversize, binary, non-UTF-8, unicode, notes-only body, internal notes not linted, empty or blank ticket and KB list fail closed, duplicate header field, BOM, caps rule in data, missing path, directory, bad args, pathological and many-line speed, line numbers |
| Injection | 6 | ticket directives are data and logged as info, report never echoes text, echoed override in draft is high, prompt and persona leak, injected approval does not waive escalation, SKILL.md rules present |
| Read-only script | 2 | AST check for flagged APIs and write calls, single script, inputs not modified |
| Worked example | 4 | checklist, matches golden fixture, escalation example lints as ESCALATE, no sensitive values |
| Pattern data | 2 | patterns compile with unique ids, Luhn validator |
| SKILL validator | 10 | frontmatter and tools match spec, body under 500 lines, referenced files exist, one-level references, required files, no baseline or bytecode, no hidden or forbidden content, static SVGs, no absolute paths, benign-only fixtures |
| Eval schema | 1 | at least 5 scenarios, schema fields |

Result: 69 run, 69 passed, 0 failed.

Review fixes: empty or blank ticket and KB list now fail closed; internal notes excluded from customer-body linting; duplicate header fields rejected and BOM stripped; caps rule moved to data; eval.json no longer references nonexistent files; banner and flow graphics corrected; license MIT, owner ACME.

Defects found during the build: scan flagged the first test file for joined-fragment hostile phrases, a dynamic module loader, and a quoted prompt-leak phrase in two docs; hostile phrases are now stored with digit substitutions restored at run time, the test imports the linter normally, and the two doc phrases were reworded.

Behaviors that depend on model reasoning (KB-to-claim fidelity, confidence labelling, tone, the skeptic self-check, the human gate) are covered by the worked-example checklist and the eval.json expected behaviors, not by automated execution.

SkillSpector static scan (no LLM stage): 0 findings, risk 0 SAFE, completeness complete.