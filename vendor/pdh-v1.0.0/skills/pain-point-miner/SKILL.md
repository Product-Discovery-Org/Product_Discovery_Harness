---
name: pain-point-miner
description: "Extracts recurring customer problems and workarounds from real reviews, interviews or communities for PDH /mine, with provenance and sample-bias checks."
license: MIT
---

# pain-point-miner

Read [the shared protocol](../../references/protocol.md) before executing this stage, including evidence, state, gates, anti-loop limits and human decisions. Load the portable checkpoint; if absent, reconstruct only supported facts. Shared protocol and this adapter override conflicting upstream guidance. Read the named upstream sections and actually use their procedure/templates; do not merely list them as inspiration. Return the shared end-of-stage output and update all four records as needed. Stop at the stated gate.

## Trigger / Input
/mine, 고객 불편 조사. Input: selected market or named existing idea, competitor list and original accessible source material.

## Procedure
1. Execute [Forjd problem ledger](../../references/upstream/forjd/startup-problem-ledger.md), Workflow, Problem ledger and Pain sharpener. Keep unknowns unknown; focus on person, triggering situation, job, obstacle, workaround and cost.
2. For actual interview notes, execute [Huryn summarize interview](../../references/upstream/phuryn/summarize-interview.md), Instructions and Output Template. Use participant IDs instead of public names, both what works and what fails, exact note locators and date. No transcript means no synthesized customer quote.
3. Independently collect positive/negative public experiences and current workarounds. Dedupe original posts/respondents; separate isolated, one-channel clustering and independent repetition. Cite counts with denominators where known, never population prevalence from convenience reviews.
4. Check whether a current release fixed the complaint. A stale complaint cannot support a present opportunity. Preserve counter-evidence and source limitations. Cluster into 3–5 themes if supported; fewer themes is valid.

## Constraints
Market/VoC collection and its table are original PDH instructions, not a translation/adaptation of Dean Peters. Reviews identify hypotheses; they don't prove buying or retention. Upstream startup-shaped/expansion screens are advisory, not required for a B2C micro-product.

## Output
Theme table: segment, situation/JTBD, observed problem, current workaround, positive/contradictory evidence, distinct origin groups/count, recency/product version, Evidence IDs and missing evidence. Include raw ledger entries for retained themes.

## Gate / Stop Condition
G2: specific segment, repeated independent problem evidence and actual workaround. Insufficient evidence → HOLD. A single review → isolated signal, no generalization. End after a bounded 60–90 minute target or evidence sufficiency; no forced quotas.
