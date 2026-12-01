---
name: decision-gate
description: "Compares actual validation results to precommitted criteria and recommends BUILD, PIVOT, HOLD or STOP for PDH /decide with a final human decision."
license: MIT
---

# decision-gate

Read [the shared protocol](../../references/protocol.md) before executing this stage, including evidence, state, gates, anti-loop limits and human decisions. Load the portable checkpoint; if absent, reconstruct only supported facts. Shared protocol and this adapter override conflicting upstream guidance. Read the named upstream sections and actually use their procedure/templates; do not merely list them as inspiration. Return the shared end-of-stage output and update all four records as needed. Stop at the stated gate.

## Trigger / Input
/decide, 개발 여부 판단. Input: locked test cards, actual raw results with provenance, evidence ledger, approved brief, hard gates and user decisions.

## Procedure
1. Execute [Forjd interview synthesis](../../references/upstream/forjd/startup-interview-synthesis.md), Workflow, Evidence quality rubric and Bias checks. Normalize by respondent/date/segment, keep contradictions, observed behavior versus opinion and the original denominator.
2. Compare every critical test to criteria fixed before collection. Missing criteria, invalid test, insufficient sample or recruitment failure → HOLD. A valid negative result may support PIVOT/STOP; choose based on which hypothesis failed, not AI scoring.
3. Execute [Forjd v1 feasibility](../../references/upstream/forjd/startup-v1-feasibility.md), evidence gate, V1 modes, Scope cutter and Feasibility questions ONLY if validation is credible. Else use its Not build-ready output. Treat why-now/founder advantage/expansion as optional context, not additional B2C hard gates.
4. BUILD requires direct customer validation/behavior relevant to the core hypothesis, all five hard gates, valid tests meeting locked criteria, approved brief and only tested/validated feature scope. E3 compliments do not pass. E4 click behavior does not validate payment or retention. E5 evidence supports only its measured claim.
5. Recommend BUILD / PIVOT / HOLD / STOP with evidence and next bounded action. Ask for the user's final choice and stop; recommendation is not approval. No automatic coding or deployment. User may override a recommendation, but record override and unmet gates; never relabel it evidence-backed BUILD.

## Constraints
No synthetic user outcomes, no sample cherry-picking, no retrospective goalposts, no blanket product validation from a single positive metric. Scope cutter can remove unvalidated features; adding features reopens only affected hypotheses with grounds.

## Output
Experiment comparison (target/actual n, metric, threshold, outcome, validity, IDs), hard gates, contradictions, validated scope, recommendation, missing evidence and user-choice checkpoint. After actual project/experiment completion record observed failures and learning.

## Gate / Stop Condition
G6. Actual data absent → WAITING_FOR_EVIDENCE/HOLD. Adequate valid falsification → PIVOT/STOP. Successful valid evidence → recommend BUILD then AWAITING_USER_DECISION. COMPLETE only after user's recorded choice; do not rerun evaluation without new grounds.
