---
name: discovery-orchestrator
description: "Runs Product Discovery Harness (PDH), routes six discovery stages, resumes checkpoints, and handles PDH status, evidence, assumptions, history and retrospective commands."
license: MIT
---

# discovery-orchestrator

Read [the shared protocol](../../references/protocol.md) before executing this stage, including evidence, state, gates, anti-loop limits and human decisions. Load the portable checkpoint; if absent, reconstruct only supported facts. Shared protocol and this adapter override conflicting upstream guidance. Read the named upstream sections and actually use their procedure/templates; do not merely list them as inspiration. Return the shared end-of-stage output and update all four records as needed. Stop at the stated gate.

## Trigger
Use for PDH, Product Discovery Harness, a complete evidence-first discovery cycle, or a PDH control command. For one named stage, route only that stage; don't restart the cycle.

## Input
User goal, existing research/idea, constraints and latest checkpoint. Default Korean B2C, solo, low cost; don't guess duration or revenue preferences.

## Procedure
1. Restore project ID, ledger, assumptions, decisions, failures, stage, criteria locks and review count. /new creates a fresh project without deleting history.
2. Audit imported artifacts against gates. Named idea can begin at pain-point-miner; completed prior gates require evidence and human choices.
3. Invoke by reading the corresponding packaged SKILL.md: [scan](../market-scanner/SKILL.md), [mine](../pain-point-miner/SKILL.md), [evaluate](../opportunity-evaluator/SKILL.md), [plan](../product-planner/SKILL.md), [validate](../validation-designer/SKILL.md), [decide](../decision-gate/SKILL.md).
4. One stage at a time. Record human market/product/brief/build choices. No criteria changes after results, no automatic reviews and no reopening excluded alternatives without new grounds.
5. /status reports missing gate requirements; /evidence reports observations plus provenance; /assumptions reports risks; /history reports actual decisions; /retro records reproduced failures and targeted fixes.

## Constraints
Do not require a specific upstream skill installation. Do not invent source access, elapsed working time, installed state or cross-chat memory. Generic upstream founder/expansion criteria are optional, not extra hard gates. No autonomous outreach or experiment execution.

## Output
Stage, evidence delta, gate, status, pending user choice, next action and checkpoint. /status does not initiate research.

## Gate / Stop Condition
Missing evidence → HOLD or WAITING_FOR_EVIDENCE. Pending human choice → AWAITING_USER_DECISION. Stop after each gate; resume only with the corresponding input. Final recommendation never executes development.
