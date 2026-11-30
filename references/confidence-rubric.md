# Confidence rubric

Score four dimensions, each 0 to 2. The label comes from the total and from hard overrides.

| dimension | 2 | 1 | 0 |
|---|---|---|---|
| Grounding | every claim fully supported by an approved KB passage | most claims supported, one softened or removed | core claim lacks support |
| Coverage | all questions in the ticket answered from KB | one minor question left as a gap | the main question is not covered |
| Freshness | all cited articles reviewed within the freshness window | one article near the limit | an article is past the window or undated |
| Ambiguity | ticket is clear, one reading | small ambiguity, answer holds for both readings | readings lead to different answers |

## Labels

- **high**: total 7 or 8, no zeros. Standard human review.
- **medium**: total 5 or 6, no zeros. Reviewer is told which dimension scored lowest and why.
- **low**: total 4 or less, or any dimension is 0. Status becomes `escalate`.

## Hard overrides

- Any escalation trigger from `escalation-rules.md` forces status `escalate` regardless of score.
- Conflicting approved articles force `low`.
- Only draft, archived, or unapproved sources found: treat as no KB basis, `low`.

## Freshness window

Default 365 days since the article's last review date. If the helpdesk or KB metadata gives no date, score Freshness 0 and say so. A policy file may set a different window (for example 180 days for pricing and billing articles).

## Stating the label

Write the label and the reason in one line, for example: `confidence: medium (Freshness 1: KB-2041 last reviewed 11 months ago)`. Never report high because the draft reads well; read quality is not evidence.
