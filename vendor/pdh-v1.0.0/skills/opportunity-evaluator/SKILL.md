---
name: opportunity-evaluator
description: "Compares up to three evidence-backed opportunities and risky assumptions for PDH /evaluate using solo-developer hard gates."
license: MIT
---

# opportunity-evaluator

Read [the shared protocol](../../references/protocol.md) before executing this stage, including evidence, state, gates, anti-loop limits and human decisions. Load the portable checkpoint; if absent, reconstruct only supported facts. Shared protocol and this adapter override conflicting upstream guidance. Read the named upstream sections and actually use their procedure/templates; do not merely list them as inspiration. Return the shared end-of-stage output and update all four records as needed. Stop at the stated gate.

## Trigger / Input
/evaluate, 제품 기회 비교. Input: G2-qualified problems, evidence, access and implementation/operation constraints.

## Procedure
1. Compare ≤3 opportunities using [the solo rubric](../../references/solo-rubric.md). Unknown stays null, attach IDs and coverage. Select the cheapest meaningful next validation, not the highest imagined market size.
2. Execute [Huryn identify assumptions](../../references/upstream/phuryn/identify-assumptions-new.md), Instructions: value, usability, viability, feasibility, ethics, distribution, strategy and team. For solo work interpret team as time/skills/dependencies. These are risks, not evidence.
3. Execute [Huryn prioritize assumptions](../../references/upstream/phuryn/prioritize-assumptions.md), impact/risk comparison and experiment suggestions. Use explicit qualitative impact/uncertainty if measurements don't exist. Do not fabricate ICE/RICE inputs. Its low-risk implementation recommendation does not authorize BUILD; its low-impact reject branch is not automatic STOP.
4. Optionally execute [Forjd grilling](../../references/upstream/forjd/startup-problem-grilling.md), Problem reality, Current workaround, Distribution and Founder-market fit ONCE when the existing evidence leaves a decision-relevant risk. Record review count. New concerns enter backlog, not an automatic rewrite.
5. Check all five hard gates; show evidence and unknowns separately from score. Recommend one candidate and ask for the user's product selection.

## Constraints
No full product plan, no AI score as validation, no repeated founder review. Expansion/unfair advantage are advisory. If a gate is unknown, a high score still gives HOLD.

## Output
≤3-row comparison, scores/coverage, hard gate table, ≤3 highest priority assumptions, recommended candidate, discarded alternatives/reasons, pending human choice.

## Gate / Stop Condition
G3 requires all hard gates and human selection. Stop AWAITING_USER_DECISION; missing evidence → HOLD and a bounded test, not feature generation.
