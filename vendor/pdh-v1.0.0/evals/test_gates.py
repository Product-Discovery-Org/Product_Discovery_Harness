"""Synthetic fixtures only. Tests the optional checker, not the LLM or market."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('gate_checker', ROOT/'scripts/check_state.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def passing_fixture():
    s = json.loads((ROOT/'references/state-template.json').read_text())
    s.update(stage='decision-gate', status='AWAITING_USER_DECISION', recommendation='BUILD')
    s['hard_gates'] = {k: True for k in s['hard_gates']}
    s['human_approvals'].update(market=True, opportunity=True, brief=True)
    s['brief'] = {'core_journeys': 1, 'features': ['F1'], 'scope_locked': True}
    # Model the shape of a real result in a test fixture. It is NOT a customer observation.
    s['evidence'] = [{'id': 'TEST-E1', 'source': 'fixture://participant/1',
                      'observation': 'synthetic fixture representing observed task completion',
                      'independent_group': 'fixture-participant-1', 'verified': True,
                      'synthetic': False, 'invalidated': False, 'evidence_level': 'E4',
                      'kind': 'behavior', 'supported_hypothesis': ['H1']}]
    s['experiments'] = [{'id': 'TEST-X1', 'hypothesis_ids': ['H1'], 'sample_target': 5,
                         'actual_sample': 5, 'valid': True, 'recruitment_valid': True,
                         'criteria_locked_at': '2026-11-01T00:00:00+09:00',
                         'started_at': '2026-11-02T00:00:00+09:00',
                         'success_criteria': 'at least 3 of 5 finish the task',
                         'failure_criteria': 'fewer than 3 of 5 finish the task',
                         'result': 'PASS', 'comparison': '4/5 >= 3/5',
                         'numeric_success_rule': {'operator': '>=', 'threshold': 0.6},
                         'observed_metric': 0.8,
                         'evidence_ids': ['TEST-E1'], 'validated_features': ['F1']}]
    return s


class Gates(unittest.TestCase):
    def test_valid_build_recommendation_still_awaits_human(self):
        self.assertTrue(mod.check(passing_fixture())['ok'])

    def test_final_build_requires_user(self):
        s = passing_fixture(); s['status'] = 'COMPLETE'
        self.assertFalse(mod.check(s)['ok'])
        s['human_approvals']['build'] = True
        self.assertTrue(mod.check(s)['ok'])

    def test_ai_95_has_no_build_evidence(self):
        s = passing_fixture(); s['ai_score'] = 95; s['evidence'][0]['evidence_level'] = 'E0'
        self.assertFalse(mod.check(s)['ok'])

    def test_single_negative_review_cannot_approve_build(self):
        s = passing_fixture(); s['evidence'][0].update(evidence_level='E1', kind='public_review')
        self.assertFalse(mod.check(s)['ok'])

    def test_access_failure_and_synthetic_results_block_build(self):
        for field, value in [('verified', False), ('synthetic', True), ('invalidated', True)]:
            s = passing_fixture(); s['evidence'][0][field] = value
            self.assertFalse(mod.check(s)['ok'], field)

    def test_customer_compliment_not_validation(self):
        s = passing_fixture(); s['evidence'][0].update(evidence_level='E3', kind='opinion')
        self.assertFalse(mod.check(s)['ok'])

    def test_evidence_cannot_support_a_different_hypothesis(self):
        s = passing_fixture(); s['experiments'][0]['hypothesis_ids'] = ['PAYMENT']
        self.assertFalse(mod.check(s)['ok'])

    def test_recruitment_failure_or_undersample_is_hold(self):
        for change in [{'actual_sample': 1}, {'recruitment_valid': False}, {'valid': False}]:
            s = passing_fixture(); s['experiments'][0].update(change)
            self.assertFalse(mod.check(s)['ok'])
            s['recommendation'] = 'HOLD'
            self.assertTrue(mod.check(s)['ok'])

    def test_goalpost_changes_block_build(self):
        for change in [{'criteria_changed_after_start': True}, {'criteria_locked_at': '2026-11-03T00:00:00+09:00'}, {'unresolved_contradiction': True}]:
            s = passing_fixture(); s['experiments'][0].update(change)
            self.assertFalse(mod.check(s)['ok'])

    def test_failed_valid_test_not_build(self):
        s = passing_fixture(); s['experiments'][0]['result'] = 'FAIL'
        self.assertFalse(mod.check(s)['ok'])
        s['recommendation'] = 'PIVOT'
        self.assertTrue(mod.check(s)['ok'])

    def test_scope_creep(self):
        s = passing_fixture(); s['brief']['features'].append('F2')
        self.assertFalse(mod.check(s)['ok'])

    def test_reported_pass_cannot_override_measured_failure(self):
        s = passing_fixture(); s['experiments'][0]['observed_metric'] = 0.2
        self.assertFalse(mod.check(s)['ok'])

    def test_sample_target_must_be_precommitted(self):
        s = passing_fixture(); del s['experiments'][0]['sample_target']
        self.assertFalse(mod.check(s)['ok'])

    def test_unknown_hard_gate_overrides_high_score(self):
        s = passing_fixture(); s['score'] = 99; s['hard_gates']['access'] = None
        self.assertFalse(mod.check(s)['ok'])

    def test_second_review_blocked(self):
        s = passing_fixture(); s['review_count'] = 2
        self.assertFalse(mod.check(s)['ok'])

    def test_revision_needs_new_evidence_or_exception(self):
        s = passing_fixture()
        s['revision'] = {'reason': 'ai_new_risk', 'affected_hypotheses': ['H1'], 'affected_sections': ['UX']}
        self.assertFalse(mod.check(s)['ok'])
        s['revision']['reason'] = 'changed_user_requirements'
        self.assertTrue(mod.check(s)['ok'])
        s['revision'].update(reason='new_external_evidence', new_evidence_ids=['TEST-E1'], prior_evidence_ids=['TEST-E1'])
        self.assertFalse(mod.check(s)['ok'])
        s['revision']['prior_evidence_ids'] = []
        self.assertTrue(mod.check(s)['ok'])

    def test_reposts_do_not_increase_independence(self):
        s = passing_fixture(); e = copy.deepcopy(s['evidence'][0]); e['id'] = 'TEST-E2'; s['evidence'].append(e)
        self.assertEqual(len(mod.check(s)['independent_groups']), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
