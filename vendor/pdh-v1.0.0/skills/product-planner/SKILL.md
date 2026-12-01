---
name: product-planner
description: "Creates and scope-locks a 1–2 page evidence-linked Product Opportunity Brief for PDH /plan after opportunity selection."
license: MIT
---

# product-planner

Read [the shared protocol](../../references/protocol.md) before executing this stage, including evidence, state, gates, anti-loop limits and human decisions. Load the portable checkpoint; if absent, reconstruct only supported facts. Shared protocol and this adapter override conflicting upstream guidance. Read the named upstream sections and actually use their procedure/templates; do not merely list them as inspiration. Return the shared end-of-stage output and update all four records as needed. Stop at the stated gate.

## Trigger / Input
/plan, 최소 제품 기획. Input: approved opportunity, G2/G3 evidence and risks; no formal build approval is implied.

## Procedure
1. Execute [Huryn OST](../../references/upstream/phuryn/opportunity-solution-tree.md), desired outcome → customer opportunities → candidate solutions. Use only known research. Compare at most 3 bounded solutions for the selected opportunity; do not generate a large tree or invent importance/satisfaction numbers.
2. Choose a single core user job/flow and ≤3 required features. Write [Product Opportunity Brief](../../references/brief-template.md). Tie each differentiation claim to an Evidence ID or clearly named hypothesis.
3. Keep distribution concrete and document exclusions. Validation section identifies assumptions and draft tests; stage 5 locks the detailed experiment.
4. Ask for user brief approval, then scope-lock. Label this a pre-validation concept, not a development plan. Any formal build schedule remains blocked until stage 6.

## Constraints
Override upstream automatic weekly updates, looping discovery, multiple opportunities and open-ended solution expansion. One concise brief; no DB/stack/detail roadmap. HTML only if explicitly requested. New criticism is an assumption, not a reason to rewrite.

## Output
1–2 pages: Target Customer, JTBD, Pain & Evidence, Current Alternative, Differentiation, Core Experience, Distribution, Validation, Out of Scope, Decision. Add checkpoint outside the brief.

## Gate / Stop Condition
G4: one journey, ≤3 features, evidence links, explicit exclusions and user approval. End scope-locked or AWAITING_USER_DECISION.
