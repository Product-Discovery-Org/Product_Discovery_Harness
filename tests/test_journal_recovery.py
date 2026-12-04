import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from engine import ROOT
from fixture_data import Fixture, card, sample
from test_focus import FocusFixture


class JournalCliTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root / "state"
        self.state.mkdir()
        self.copy = self.root / "recovered"

    def cli(self, *args, state=None, error=None):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/pdh.py"), "--state-dir",
                                 str(state or self.state), *map(str, args)], text=True, capture_output=True)
        if error is not None:
            self.assertNotEqual(0, result.returncode)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(0, result.returncode, result.stderr)
        return result.stdout

    def test_output_aliases_preserve_state_files(self):
        self.cli("init", "zero")
        for name in ("empty-round", "finish-inventory"):
            self.cli("apply", "zero", ROOT / f"tests/fixtures/{name}.json")
        alias_dir = self.root / "STATE"
        if not alias_dir.exists():  # Exercise the same locations on case-sensitive Linux.
            alias_dir.symlink_to(self.state, target_is_directory=True)
        for name in ("zero.json", ".zero.lock"):
            protected = self.state / name
            original = protected.read_bytes()
            identity = protected.stat().st_ino
            for alias in (alias_dir / name, self.state / name.upper(), alias_dir / name.upper()):
                with self.subTest(alias=alias):
                    self.cli("report", "zero", "--output", alias, error="state journal")
                    self.assertEqual(original, protected.read_bytes())
                    self.assertEqual(identity, protected.stat().st_ino)
            hardlink = self.root / f"{name}.md"
            hardlink.hardlink_to(protected)
            self.cli("report", "zero", "--output", hardlink, error="state journal")
            self.assertTrue(hardlink.samefile(protected))
        output = alias_dir / "report.md"
        self.cli("report", "zero", "--output", output)
        self.assertIn("최종 후보 0개", output.read_text())

    def test_recover_paused_historical_start(self):
        f = FocusFixture().begin().source_setup()
        locked = f.event("lock_test", test_id="pilot", scope="evidence_only", card=card(feature_ids=[]))
        criteria = locked.candidates["fixture"]["tests"]["pilot"]["digest"]
        f.approve("experiment_execution", "pilot")
        f.gap(test_id="pilot")
        f.close()
        f.event("research_priority", outcome="PARK", reason="Pause", reopen_if="New evidence")
        through = len(f.journal["events"])
        f.journal["events"].append(dict(type="start_test", candidate="fixture", test_id="pilot",
                                        criteria_digest=criteria, at=f.journal["events"][-1]["at"]))
        journal = self.state / "test.json"
        journal.write_text(json.dumps(f.journal))
        original = journal.read_bytes()
        self.cli("check", "test", error="paused research")
        diagnostic = json.loads(self.cli("recover", "test"))
        self.assertEqual(through + 1, diagnostic["first_invalid_event"])
        self.assertEqual(f.journal["events"], diagnostic["events"])
        self.cli("recover", "test", "--through", through + 1, "--output-dir", self.copy, error="Choose --through")
        self.cli("recover", "test", "--through", through, "--output-dir", self.state, error="outside")
        args = ("recover", "test", "--through", through, "--output-dir", self.copy)
        self.cli(*args)
        self.cli(*args, error="File exists")
        self.cli("check", "test", state=self.copy)
        view = json.loads(self.cli("view", "test", "--candidate", "fixture", state=self.copy))
        self.assertNotIn("started_at", view["tests"]["pilot"])
        self.assertEqual("PARK", view["research_priority"]["outcome"])
        self.cli("resume-focus", "test", "--gap", "recent-problem", "--reason", "New evidence", state=self.copy)
        self.assertEqual(original, journal.read_bytes())

    def test_recovery_never_copies_old_build_or_development_authority(self):
        f = Fixture().begin().shortlist()
        f.add("finish", reason="inventory_exhausted")
        f.approve("product_selection", "fixture")
        brief = f.plan().candidates["fixture"]["brief"]["digest"]
        f.approve("brief_approval", brief)
        f.lock()
        f.approve("experiment_execution", "t1")
        f.start()
        f.event("evidence", rows=[sample("direct", kind="product_behavior", level=4, experiment_id="t1")])
        c = f.result().candidates["fixture"]
        before_build = len(f.journal["events"])
        f.event("build_ready", rationale="Previously passed", unresolved_critical_contradictions=[])
        f.approve("development", brief)
        f.approve("deployment", "staging")
        f.event("assumption", item=dict(c["assumptions"]["problem"], id="new-risk"))
        last = f.journal["events"][-1]["at"]
        f.journal["events"].append(dict(type="approve", action="deployment", actor="user", scope="prod",
                                        user_message_ref="Past message", at=last, candidate="fixture"))
        journal = self.state / "test.json"
        journal.write_text(json.dumps(f.journal))
        result = json.loads(self.cli("recover", "test", "--through", len(f.journal["events"]) - 1,
                                     "--output-dir", self.copy))
        self.assertEqual(list(range(before_build + 1, before_build + 4)), result["withheld_events"])
        view = json.loads(self.cli("view", "test", "--candidate", "fixture", state=self.copy))
        self.assertNotEqual("BUILD_READY", view["status"])
        self.assertIn("new-risk", view["assumptions"])
        self.assertFalse(any(a["action"] in {"development", "deployment"} for a in view["approvals"]))
        self.cli("approve", "test", "fixture", "development", "--scope", brief, "--user-message-ref",
                 "New message", state=self.copy, error="BUILD_READY")

        # A future observation used to pass. Keep the raw record and inspect the revised verdict.
        evidence = next(e for e in f.journal["events"] if e["type"] == "evidence" and e["rows"][0]["id"] == "direct")
        evidence["rows"][0]["observed_at"] = "2099-01-01"
        journal.write_text(json.dumps(f.journal))
        diag = json.loads(self.cli("recover", "test"))
        self.assertEqual(before_build + 1, diag["first_invalid_event"])
        elsewhere = self.root / "rechecked"
        self.cli("recover", "test", "--through", before_build, "--output-dir", elsewhere)
        view = json.loads(self.cli("view", "test", "--candidate", "fixture", state=elsewhere))
        self.assertEqual("HOLD", view["tests"]["t1"]["result"]["outcome"])
