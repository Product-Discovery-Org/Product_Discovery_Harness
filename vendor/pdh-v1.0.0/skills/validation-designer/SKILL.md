---
name: validation-designer
description: "Designs low-cost tests with locked success/failure criteria for one to three risky assumptions for PDH /validate and waits for real results."
license: MIT
---

# validation-designer

Read [the shared protocol](../../references/protocol.md) before executing this stage, including evidence, state, gates, anti-loop limits and human decisions. Load the portable checkpoint; if absent, reconstruct only supported facts. Shared protocol and this adapter override conflicting upstream guidance. Read the named upstream sections and actually use their procedure/templates; do not merely list them as inspiration. Return the shared end-of-stage output and update all four records as needed. Stop at the stated gate.

## Trigger / Input
/validate, 검증 실험 설계. Input: approved brief, risky assumptions and recruitment/budget constraints. Earlier HOLD may route here for a narrowly scoped evidence-gathering test; this does not bypass G3/G4 for later BUILD.

## Procedure
1. Execute [Forjd validation designer](../../references/upstream/forjd/startup-validation-test-designer.md), Workflow, Test types, Non-leading interview questions and Test setup. Choose the fastest valid test for the riskiest assumption, not a full MVP.
2. Execute [Huryn experiments](../../references/upstream/phuryn/brainstorm-experiments-new.md), XYZ hypothesis and per-experiment method/metric/threshold. Compare 2–3 methods if helpful, then commit to the cheapest valid method for 1–3 assumptions.
3. If interviews are appropriate, use [Huryn interview script](../../references/upstream/phuryn/interview-script.md), Opening, past/current behavior exploration, Mom Test rules and note template. Hypothetical questions are exploratory, not validation. Ask about recent actual behavior and paid/time alternatives.
4. Write [test card](../../references/test-card.md): segment, recruitment channel, sample target, denominator/exclusions, dates, metric, threshold, failure/stop criteria, validity checks, owner/cost, criterion lock timestamp and tested features. Lock before execution.
5. State what the measurement supports: CTA/signup ≠ payment; stated intent ≠ actual use; access failure ≠ no demand. A waitlist does not demonstrate willingness to pay despite upstream grouping of pre-order/waitlist.
6. Plan only. Do not contact people, publish pages, charge money or invent results. Any later execution requires task-specific authorization. A prototype needs a hypothesis, timebox and disposal plan, not BUILD approval.

## Constraints
No result-based threshold changes. No sample size as universal statistical proof. If target/criteria are arbitrary, mark them as explicit pilot decision rules, not confidence guarantees. Preserve relevant upstream consent, privacy and honest delivery instructions.

## Output
1–3 test cards, locked criteria, user-run collection steps, limitations and a blank results form.

## Gate / Stop Condition
G5: complete criteria/recruitment plan fixed before data. End WAITING_FOR_EVIDENCE until actual results arrive. Do not advance to a positive decision from the design alone.
