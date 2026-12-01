import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evidence import Invalid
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
