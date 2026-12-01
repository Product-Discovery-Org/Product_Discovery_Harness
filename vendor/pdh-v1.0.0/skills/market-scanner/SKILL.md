---
name: market-scanner
description: "Finds evidence-backed market candidates and alternatives for PDH /scan before product features are planned."
license: MIT
---

# market-scanner

Read [the shared protocol](../../references/protocol.md) before executing this stage, including evidence, state, gates, anti-loop limits and human decisions. Load the portable checkpoint; if absent, reconstruct only supported facts. Shared protocol and this adapter override conflicting upstream guidance. Read the named upstream sections and actually use their procedure/templates; do not merely list them as inspiration. Return the shared end-of-stage output and update all four records as needed. Stop at the stated gate.

## Trigger / Input
/scan, 시장 탐색. Input: interests, reachable audiences, geography, solo constraints and checkpoint.

## Procedure
1. Use [Forjd problem inventory](../../references/upstream/forjd/startup-problem-inventory.md), Workflow, Problem sources and Inventory format, to find concrete problem arenas and reachable workflows before products.
2. Use [Huryn competitor analysis](../../references/upstream/phuryn/competitor-analysis.md), competitor identification and comparison procedure, to examine real services and manual substitutes. Apply only current market/alternative observations now; defer product recommendations, positioning, sales tactics and feature designs.
3. Search actual Korean product pages, current prices/changelogs, relevant public review/community sources and non-use/manual alternatives. Record date, source bias, current version, observation versus inference, access failures and counter-evidence. No fake market size.
4. Present ≤10 candidates; suggest 1–3 based on reachable unmet tasks and evidence. A crowded market can have a viable niche. An empty market may mean weak demand. Expansion and novelty are optional.

## Constraints
This adapter's market mapping is independently written from the user's v1.0 and MIT procedures. No Dean Peters template/text is used. Replace upstream numeric inventory scoring with the shared rubric only at evaluation. Do not design features/UI/DB/stack.

## Output
Table: market, customer/situation, real services/substitutes, Evidence IDs, potential unmet task (hypothesis), access route, limitations; 1–3 recommended markets and explicit selection request.

## Gate / Stop Condition
G1: credible source-backed alternatives and user market selection. Stop pending selection; if sources unavailable, record HOLD and smallest next research action.
