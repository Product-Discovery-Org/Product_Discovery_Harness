from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evidence import Invalid
from fixture_data import card
from market_tree import market_tree
from test_focus import FocusFixture


class MarketTreeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name)
        self.manifest = {"market": "Fixture niche", "branches": [
            {"run": "first", "name": "First branch"}, {"run": "second", "name": "Second branch"}
        ]}

    def write_run(self, run_id, fixture):
        (self.state / f"{run_id}.json").write_text(json.dumps({**fixture.journal, "id": run_id}))

    def tree(self):
        return market_tree(self.manifest, self.state, lambda path: json.loads(path.read_text()))

    def test_starts_next_sibling_and_retains_held_followup(self):
        first = FocusFixture().begin().source_setup()
        first.add("reserve_web", count=3, phase="customer", purpose="Fixture")
        first.gap()
        first.close()
        self.write_run("first", first)
        result = self.tree()
        self.assertEqual("start_branch", result["next"]["task"])
        self.assertEqual("second", result["next"]["run"])
        self.assertEqual(3, result["web_calls"])
        self.assertEqual(["recent-problem"], result["branches"][0]["resume_options"])
        self.assertEqual([], result["shortlisted_runs"])

    def test_running_branch_is_continued_before_opening_more(self):
        self.write_run("second", FocusFixture().begin())
        self.assertEqual("continue_branch", self.tree()["next"]["task"])
        self.assertEqual("second", self.tree()["next"]["run"])

    def test_held_branches_report_research_and_scoped_experiment_actions(self):
        research = FocusFixture().begin().source_setup()
        research.gap(method="Review independent public records.")
        research.close()
        self.write_run("first", research)

        pilot = FocusFixture().begin().source_setup()
        pilot.gap(key="separate-question", kind="competition")
        test = card(metric_kind="problem_behavior", feature_ids=[], contact_required=True, cost_krw=1000)
        locked = pilot.event("lock_test", test_id="pilot", scope="evidence_only", card=test)
        pilot.gap(key="pilot-gap", test_id="pilot")
        pilot.close()
        pilot.approve("experiment_execution", "pilot")
        self.write_run("second", pilot)

        result = self.tree()
        self.assertEqual("review_followup", result["next"]["task"])
        self.assertEqual("pilot", result["next"]["action"]["test_id"])
        self.assertEqual([], result["shortlisted_runs"])
        research_step, = result["branches"][0]["followups"]
        self.assertEqual("resume_focus", research_step["task"])
        self.assertEqual("Review independent public records.", research_step["method"])
        separate, step = result["branches"][1]["followups"]
        self.assertEqual("resume_focus", separate["task"])
        self.assertEqual("request_approval", step["task"])
        self.assertEqual("pilot", step["test_id"])
        self.assertEqual(["customer_contact", "paid_experiment"], step["missing_approvals"])

        pilot.approve("customer_contact", "pilot")
        pilot.approve("paid_experiment", "pilot")
        self.write_run("second", pilot)
        self.assertEqual("start_test", self.tree()["branches"][1]["followups"][1]["task"])
        criteria = locked.candidates["fixture"]["tests"]["pilot"]["digest"]
        pilot.event("start_test", test_id="pilot", criteria_digest=criteria)
        self.write_run("second", pilot)
        self.assertEqual("await_result", self.tree()["branches"][1]["followups"][1]["task"])

        self.manifest["branches"].append({"run": "third", "name": "Unstarted branch"})
        pending = self.tree()["next"]
        self.assertEqual("review_followup", pending["task"])
        self.assertEqual("await_result", pending["action"]["task"])
        self.assertIn("deferred_waits", pending["action"]["guidance"])

        self.manifest["branches"][1]["deferred_waits"] = ["pilot"]
        self.assertEqual("start_branch", self.tree()["next"]["task"])
        self.assertEqual("await_result", self.tree()["branches"][1]["followups"][1]["task"])

        pilot.event("result", test_id="pilot", criteria_digest=criteria, sample_n=0,
                    metric_value=0, valid=False, raw_locator="Fixture notes",
                    rationale="No valid observations", evidence_ids=[])
        self.write_run("second", pilot)
        result = self.tree()
        step = result["branches"][1]["followups"][1]
        self.assertEqual(("review_result", "HOLD"), (step["task"], step["outcome"]))
        self.assertEqual([], result["shortlisted_runs"])

    def test_completed_result_precedes_unstarted_card_until_acknowledged(self):
        pilot = FocusFixture().begin().source_setup()
        for key in ("new", "completed"):
            run = pilot.event("lock_test", test_id=key, scope="evidence_only",
                              card=card(metric_kind="problem_behavior", feature_ids=[]))
            pilot.gap(key=key, test_id=key)
        pilot.close()
        digest = run.candidates["fixture"]["tests"]["completed"]["digest"]
        pilot.approve("experiment_execution", "completed")
        pilot.event("start_test", test_id="completed", criteria_digest=digest)
        pilot.event("result", test_id="completed", criteria_digest=digest, sample_n=0,
                    metric_value=0, valid=False, raw_locator="Fixture notes",
                    rationale="No valid observations", evidence_ids=[])
        self.write_run("first", pilot)
        self.assertEqual("review_result", self.tree()["next"]["action"]["task"])
        self.manifest["branches"][0]["reviewed_results"] = {"completed": self.tree()["next"]["action"]["result_digest"]}
        self.assertEqual("new", self.tree()["next"]["action"]["test_id"])
        self.manifest["branches"][0]["reviewed_results"] = ["new"]
        restored = self.tree()
        self.assertEqual(["new"], restored["branches"][0]["stale_card_ids"]["reviewed_results"])
        self.assertEqual("review_result", restored["next"]["action"]["task"])

    def test_later_active_result_and_continuation_precede_earlier_approval(self):
        held = FocusFixture().begin().source_setup()
        test = card(metric_kind="problem_behavior", feature_ids=[])
        held.event("lock_test", test_id="early", scope="evidence_only", card=test)
        held.gap(test_id="early")
        held.close()
        self.write_run("first", held)

        active = FocusFixture().begin().source_setup()
        active.event("lock_test", test_id="new", scope="evidence_only", card=test)
        locked = active.event("lock_test", test_id="done", scope="evidence_only", card=test)
        digest = locked.candidates["fixture"]["tests"]["done"]["digest"]
        active.approve("experiment_execution", "done")
        active.event("start_test", test_id="done", criteria_digest=digest)
        active.event("result", test_id="done", criteria_digest=digest, sample_n=0,
                     metric_value=0, valid=False, raw_locator="Fixture notes",
                     rationale="No valid observations", evidence_ids=[])
        self.write_run("second", active)
        self.assertEqual("review_result", self.tree()["next"]["action"]["task"])
        self.manifest["branches"][1]["reviewed_results"] = {"done": self.tree()["next"]["action"]["result_digest"]}
        step = self.tree()["next"]
        self.assertEqual(("continue_branch", "second", "new"), (step["task"], step["run"], step["action"]["test_id"]))
        active.gap(test_id="done")
        active.close()
        self.write_run("second", active)
        self.manifest["branches"][1]["reviewed_results"] = []
        self.assertEqual("second", self.tree()["next"]["run"])

    def test_unlinked_completed_card_survives_gates_and_close(self):
        f = FocusFixture().begin().source_setup()
        locked = f.event("lock_test", test_id="pilot", scope="evidence_only",
                         card=card(metric_kind="problem_behavior", feature_ids=[]))
        criteria = locked.candidates["fixture"]["tests"]["pilot"]["digest"]
        f.approve("experiment_execution", "pilot")
        f.event("start_test", test_id="pilot", criteria_digest=criteria)
        f.event("result", test_id="pilot", criteria_digest=criteria, sample_n=0, metric_value=0,
                valid=False, raw_locator="Fixture", rationale="No observations", evidence_ids=[])
        self.write_run("first", f)
        previous_digest = self.tree()["next"]["action"]["result_digest"]
        f.journal["events"][-1]["rationale"] = "Changed observations after journal restore"
        f.gap()
        closed = deepcopy(f)
        closed.close()
        f.assessment()
        f.mine()
        for fixture, task in ((f, "evaluate"), (f, "audit"), (closed, "review")):
            with self.subTest(task=task):
                if task == "audit":
                    f.evaluate()
                run = fixture.run()
                self.assertEqual(task, run.next(run.now)["task"])
                self.write_run("first", fixture)
                branch = self.manifest["branches"][0]
                branch["reviewed_results"] = {"pilot": previous_digest}
                step = self.tree()["next"]["action"]
                self.assertEqual(("review_result", "pilot"), (step["task"], step["test_id"]))
                branch["reviewed_results"]["pilot"] = step["result_digest"]
                self.assertNotEqual("review_followup", self.tree()["next"]["task"])

    def test_session_cap_does_not_hide_a_linked_experiment(self):
        held = FocusFixture(sessions=1).begin().source_setup()
        held.gap(key="unlinked")
        test = card(metric_kind="problem_behavior", feature_ids=[])
        held.event("lock_test", test_id="pilot", scope="evidence_only", card=test)
        held.gap(key="pilot-gap", test_id="pilot")
        held.close()
        self.write_run("first", held)

        result = self.tree()["branches"][0]
        self.assertEqual([], result["resume_options"])
        step, = result["followups"]
        self.assertFalse(step["can_resume"])
        self.assertEqual("request_approval", step["task"])
        self.assertEqual(["experiment_execution"], step["missing_approvals"])

    def test_review_starts_only_after_a_real_shortlist(self):
        first = FocusFixture().begin().source_setup()
        first.assessment()
        first.mine()
        first.evaluate()
        first.audit()
        self.write_run("first", first)
        self.assertEqual("continue_branch", self.tree()["next"]["task"])
        first.add("finish", reason="shortlist_cap")
        self.write_run("first", first)
        result = self.tree()
        self.assertEqual("review_shortlist", result["next"]["task"])
        self.assertEqual(["first"], result["shortlisted_runs"])

    def test_all_planned_branches_can_end_with_zero_recommendations(self):
        first = FocusFixture().begin()
        first.event("disposition", outcome="PARKED", code="out_of_scope", reason="Fixture boundary",
                    evidence_ids=[])
        first.add("finish", reason="round_budget")
        for run_id in ("first", "second"):
            self.write_run(run_id, first)
        result = self.tree()
        self.assertEqual("branches_exhausted", result["next"]["task"])
        self.assertFalse(result["shortlisted_runs"])

    def test_different_market_and_duplicate_run_are_rejected(self):
        first = FocusFixture().begin()
        first.journal["focus"]["market"] = "A different market"
        self.write_run("first", first)
        with self.assertRaisesRegex(Invalid, "must be a focus run in this market"):
            self.tree()
        self.manifest["market"] = "A different market"
        self.manifest["branches"][1]["run"] = "first"
        with self.assertRaisesRegex(Invalid, "unique run ID"):
            self.tree()
