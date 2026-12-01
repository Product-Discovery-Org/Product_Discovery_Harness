# Portable checkpoint fields

Start from state-template.json. Empty arrays mean no evidence, not a complete project. The helper checks consistency of supplied fields; it cannot verify authenticity. Keep actual project data outside the installed plugin directory.

Evidence `supported_hypothesis` is a list of hypothesis IDs; `independent_group` identifies the original respondent/post/event, not a republisher URL. `kind` is one of hypothesis, market_signal, public_review, opinion, direct_validation, behavior, payment, repeat_usage. `verified` means the operator actually accessed the cited material; `synthetic` and `invalidated` explicitly exclude evidence from positive build checks. Retain source limitations/counter-evidence even for verified rows.

Before passing a state to scripts/check_state.py:

- Set hard_gates.customer/problem/access/solo_feasibility/constraints_clear to true/false/null based on the documented audit, not an AI overall score.
- Set human_approvals.market/opportunity/brief/build only from an explicit recorded user decision. BUILD recommendation with build=false remains AWAITING_USER_DECISION, not COMPLETE.
- Set brief.core_journeys, features (stable feature IDs), scope_locked.
- Each critical experiment needs id, hypothesis_ids, sample_target, actual_sample, valid, recruitment_valid, criteria_locked_at and started_at (ISO 8601 timestamps with timezone), success_criteria, failure_criteria, result (PASS/FAIL/INCONCLUSIVE), comparison, evidence_ids, validated_features. Record deviations through criteria_changed_after_start and unresolved_contradiction. Use numeric_success_rule {operator: ">=", threshold: 0.6} and observed_metric: 0.8 when a numeric criterion applies; the helper recomputes this comparison. Supported operators: >=, >, <=, <, ==. Qualitative comparisons require a documented manual judgment; text alone cannot be independently graded by this checker.
- A revision needs reason, new_evidence_ids, prior_evidence_ids, affected_hypotheses, affected_sections. Exceptions: factual_error, safety_error, legal_error, changed_user_requirements. Reusing an old ID or AI criticism is not fresh evidence. Retain per-artifact evidence fingerprints and review count in the project checkpoint; reset a counter only after a documented relevant change.

The helper is an optional diagnostic, not a state database, source authenticator, automatic transition engine or permission to code. Earlier stage gates and source independence need semantic audit with protocol.md. Report checker output separately from investment recommendation.
