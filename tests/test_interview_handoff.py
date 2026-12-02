from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_focus import FocusFixture
from engine import ROOT
from fixture_data import card
from pdh import interview_handoff


class InterviewHandoffTests(unittest.TestCase):
    def test_execution_approval_for_non_contact_card_cannot_produce_recruitment_pack(self):
        fixture = FocusFixture().begin().source_setup()
        fixture.event("lock_test", test_id="desk", scope="evidence_only",
                      card=card(metric_kind="problem_behavior", feature_ids=[], contact_required=False))
        approved = fixture.approve("experiment_execution", "desk")
        with self.assertRaisesRegex(ValueError, "contact_required"):
            interview_handoff(approved, "fixture", "desk")

    def test_cli_derives_preparation_without_changing_the_journal(self):
        fixture = FocusFixture().begin().source_setup()
        fixture.event("lock_test", test_id="pilot", scope="evidence_only",
                      card=card(metric_kind="problem_behavior", feature_ids=[], contact_required=True,
                                cost_krw=1000, denominator="Eligible participants completing the interview",
                                success_rule="Observed behavior", failure_rule="Alternative suffices"))
        fixture.gap(test_id="pilot")
        run = fixture.close()
        digest = run.candidates["fixture"]["tests"]["pilot"]["digest"]
        with TemporaryDirectory() as temp:
            state = Path(temp) / "state"
            state.mkdir()
            journal = state / "test.json"
            journal.write_text(json.dumps(fixture.journal), encoding="utf-8")
            original = journal.read_bytes()
            command = [sys.executable, "-B", str(ROOT / "scripts/pdh.py"), "--state-dir", str(state),
                       "handoff", "test", "--candidate", "fixture", "--test", "pilot"]
            output = Path(temp) / "interview.md"
            subprocess.run([*command, "--output", str(output)], check=True, capture_output=True)
            content = output.read_text(encoding="utf-8")
            for expected in ("승인 대기", "experiment_execution", "customer_contact", "paid_experiment",
                             "Eligible participants completing the interview", "Observed behavior",
                             "Alternative suffices", digest, "모집 문안 초안"):
                self.assertIn(expected, content)
            refusal = subprocess.run([*command, "--output", str(journal)], capture_output=True)
            self.assertNotEqual(0, refusal.returncode)
            self.assertEqual(original, journal.read_bytes())

        fixture.approve("experiment_execution", "pilot")
        fixture.approve("customer_contact", "pilot")
        approved = fixture.approve("paid_experiment", "pilot")
        self.assertIn("`start_test` 이벤트 필요", interview_handoff(approved, "fixture", "pilot"))
        started = fixture.event("start_test", test_id="pilot", criteria_digest=digest)
        self.assertIn("관찰 수집 단계", interview_handoff(started, "fixture", "pilot"))

    def test_parked_interview_returns_reopening_condition_without_recruitment(self):
        fixture = FocusFixture().begin().source_setup()
        fixture.event("lock_test", test_id="parked", scope="evidence_only",
                      card=card(metric_kind="problem_behavior", feature_ids=[], contact_required=True))
        fixture.gap(test_id="parked")
        fixture.close()
        parked = fixture.event("research_priority", outcome="PARK", reason="Existing method suffices",
                               reopen_if="Independent reports of rework", evidence_ids=[])
        output = interview_handoff(parked, "fixture", "parked")
        self.assertIn("Independent reports of rework", output)
        self.assertNotIn("모집 문안 초안", output)
        self.assertNotIn("필요한 승인", output)

    def test_requires_a_locked_problem_behavior_card(self):
        fixture = FocusFixture().begin().source_setup()
        run = fixture.event("lock_test", test_id="other", scope="evidence_only", card=card(feature_ids=[]))
        for test_id in ("missing", "other"):
            with self.subTest(test_id=test_id), self.assertRaisesRegex(ValueError, "Lock an evidence_only"):
                interview_handoff(run, "fixture", test_id)
