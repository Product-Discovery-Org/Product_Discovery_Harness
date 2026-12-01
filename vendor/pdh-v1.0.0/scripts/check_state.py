#!/usr/bin/env python3
"""Optional consistency check. Never authenticates evidence or approves investment."""
import json
import sys
from datetime import datetime
import operator


def timestamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def check(state):
    errors = []
    evidence = state.get('evidence', [])
    by_id = {e.get('id'): e for e in evidence}
    if len(by_id) != len(evidence) or None in by_id:
        errors.append('Evidence IDs must be present and unique')
    levels = {'E0', 'E1', 'E2', 'E3', 'E4', 'E5'}
    for e in evidence:
        if e.get('evidence_level') not in levels:
            errors.append(f"{e.get('id')}: unknown evidence level")
        if e.get('verified') and e.get('evidence_level') != 'E0':
            if not e.get('source') or not e.get('observation') or not e.get('independent_group'):
                errors.append(f"{e.get('id')}: verified external evidence lacks provenance")
    usable = {k: e for k, e in by_id.items()
              if e.get('verified') is True and e.get('source')
              and not e.get('synthetic') and not e.get('invalidated')
              and e.get('evidence_level') in levels - {'E0'}}
    groups = sorted({e['independent_group'] for e in usable.values() if e.get('independent_group')})
    if state.get('review_count', 0) > 1:
        errors.append('More than one review for the unchanged evidence/artifact set')
    rev = state.get('revision')
    if rev:
        exceptions = {'factual_error', 'safety_error', 'legal_error', 'changed_user_requirements'}
        fresh = set(rev.get('new_evidence_ids', [])) - set(rev.get('prior_evidence_ids', []))
        if rev.get('reason') not in exceptions and not (fresh & usable.keys()):
            errors.append('Revision requires new usable external evidence or an allowed correction')
        if not rev.get('affected_hypotheses') or not rev.get('affected_sections'):
            errors.append('Revision must name affected hypotheses and sections')
    recommendation = state.get('recommendation', 'HOLD')
    if recommendation not in {'BUILD', 'PIVOT', 'HOLD', 'STOP'}:
        errors.append('Unknown investment recommendation')
    if recommendation == 'BUILD':
        required = {'customer', 'problem', 'access', 'solo_feasibility', 'constraints_clear'}
        hard = state.get('hard_gates', {})
        if any(hard.get(k) is not True for k in required):
            errors.append('All five hard gates must be explicitly true')
        approvals = state.get('human_approvals', {})
        if any(approvals.get(k) is not True for k in ['market', 'opportunity', 'brief']):
            errors.append('Earlier market/opportunity/brief selections must be recorded')
        brief = state.get('brief', {})
        features = brief.get('features', [])
        if brief.get('core_journeys') != 1 or not 1 <= len(features) <= 3 or not brief.get('scope_locked'):
            errors.append('Brief needs one journey, 1–3 features and scope lock')
        tests = state.get('experiments', [])
        if not 1 <= len(tests) <= 3:
            errors.append('BUILD needs 1–3 actual critical experiments')
        validated_features = set()
        for t in tests:
            tid = t.get('id', '?')
            if not isinstance(t.get('sample_target'), int) or t.get('sample_target', 0) < 1:
                errors.append(f'{tid}: precommitted positive sample target is required')
            if t.get('actual_sample', 0) < max(1, t.get('sample_target', 0)):
                errors.append(f'{tid}: insufficient sample; HOLD')
            if t.get('valid') is not True or t.get('recruitment_valid') is not True:
                errors.append(f'{tid}: invalid test/recruitment; HOLD')
            try:
                locked, started = timestamp(t['criteria_locked_at']), timestamp(t['started_at'])
                if locked >= started or not t.get('success_criteria') or not t.get('failure_criteria'):
                    errors.append(f'{tid}: criteria must be complete and locked before collection')
            except (KeyError, ValueError, TypeError, AttributeError):
                errors.append(f'{tid}: missing/invalid criterion lock timestamps')
            if t.get('criteria_changed_after_start') or t.get('unresolved_contradiction'):
                errors.append(f'{tid}: changed criteria or critical contradiction')
            if t.get('result') != 'PASS' or not t.get('comparison'):
                errors.append(f'{tid}: no passing result with criterion comparison')
            rule = t.get('numeric_success_rule')
            if rule is not None:
                operations = {'>=': operator.ge, '>': operator.gt, '<=': operator.le,
                              '<': operator.lt, '==': operator.eq}
                op = operations.get(rule.get('operator'))
                value, threshold = t.get('observed_metric'), rule.get('threshold')
                if not op or not isinstance(value, (int, float)) or not isinstance(threshold, (int, float)) or not op(value, threshold):
                    errors.append(f'{tid}: measured metric does not meet the locked numeric threshold')
            core_ids = set(t.get('hypothesis_ids', []))
            linked = [usable[eid] for eid in t.get('evidence_ids', []) if eid in usable]
            direct = [e for e in linked if e.get('evidence_level') in {'E3', 'E4', 'E5'}
                      and e.get('kind') in {'direct_validation', 'behavior', 'payment', 'repeat_usage'}]
            # Every tested critical hypothesis needs relevant direct evidence, not one global high grade.
            covered = set().union(*(set(e.get('supported_hypothesis', [])) for e in direct)) if direct else set()
            if not core_ids or not core_ids <= covered:
                errors.append(f'{tid}: missing relevant direct validation/behavior for critical hypotheses')
            if any(eid not in usable for eid in t.get('evidence_ids', [])):
                errors.append(f'{tid}: result references inaccessible, synthetic or invalid evidence')
            validated_features.update(t.get('validated_features', []))
        if not set(features) <= validated_features:
            errors.append('Development scope contains unvalidated features')
        if state.get('status') == 'COMPLETE' and approvals.get('build') is not True:
            errors.append('Final human build decision is pending')
    return {'ok': not errors, 'errors': errors, 'independent_groups': groups,
            'usable_evidence_count': len(usable),
            'scope': 'structured consistency only; source authenticity and conversational compliance unverified'}


if __name__ == '__main__':
    try:
        result = check(json.load(open(sys.argv[1])))
    except (OSError, ValueError, TypeError, IndexError) as exc:
        result = {'ok': False, 'errors': [str(exc)]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result['ok'] else 1)
