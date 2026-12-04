import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fixture_data import Fixture, sample


CLI = Path(__file__).resolve().parents[1] / "scripts" / "dev.py"


class DevelopmentTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.state = self.root / "state"

    def cli(self, *args, cwd=None, error=None):
        result = subprocess.run([sys.executable, "-B", str(CLI), "--state-dir", str(self.state), *args],
                                cwd=cwd or self.root, capture_output=True, text=True)
        if error is not None:
            self.assertNotEqual(0, result.returncode)
            self.assertIn(error, result.stderr)
            return None
        self.assertEqual(0, result.returncode, result.stderr)
        return json.loads(result.stdout)

    def git(self, repo, *args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

    def init_repo(self, name):
        repo = self.root / name
        repo.mkdir()
        self.git(repo, "init", "-q", "-b", "main")
        return repo

    def start(self, task, repo, *args, **kwargs):
        return self.cli("start", task, "--repo", str(repo), "--goal", "Add settings",
                        "--acceptance", "Settings survive refresh", *args, **kwargs)

    def test_two_repositories_resume_from_either_worktree(self):
        first = self.init_repo("first project")
        second = self.init_repo("second")
        nested = first / "src"
        nested.mkdir()
        self.start("first", ".", cwd=nested)
        self.start("second", second)
        self.start("first", second, error="Task already exists")
        (nested / "settings.txt").write_text("updated", encoding="utf-8")
        self.git(first, "symbolic-ref", "HEAD", "refs/heads/change-settings")
        self.cli("checkpoint", "first", "--status", "complete", "--note", "Implemented",
                 error="Record verification")
        self.cli("checkpoint", "first", "--status", "complete", "--note", "Implemented",
                 "--verification", "Values survive refresh", cwd=second)

        tasks = {task["id"]: task for task in self.cli("list", cwd=second)}
        self.assertEqual({"first": "complete", "second": "in_progress"},
                         {key: task["status"] for key, task in tasks.items()})
        resumed = self.cli("view", "first", cwd=second)
        self.assertEqual(str(first), resumed["repo"])
        self.assertEqual("main", resumed["baseline"]["branch"])
        self.assertFalse(resumed["baseline"]["dirty"])
        self.assertEqual("change-settings", resumed["workspace"]["branch"])
        self.assertTrue(resumed["workspace"]["dirty"])
        self.assertEqual(["Values survive refresh"], resumed["checkpoints"][0]["verification"])
        self.assertEqual("updated", (nested / "settings.txt").read_text(encoding="utf-8"))

    def test_missing_worktree_preserves_history_and_allows_recording_a_blocker(self):
        repo = self.init_repo("movable")
        self.start("move", repo)
        repo.rename(self.root / "moved")
        self.cli("checkpoint", "move", "--status", "blocked", "--note", "Worktree moved",
                 "--next", "Locate original worktree")
        task = self.cli("view", "move")
        self.assertEqual("blocked", task["status"])
        self.assertEqual("Locate original worktree", task["next_action"])
        self.assertIsNone(task["workspace"])
        self.assertIn(str(repo), task["workspace_error"])

    def test_list_query_finds_prior_decisions_across_worktrees(self):
        first = self.init_repo("events-preview")
        second = self.init_repo("events-release")
        self.start("initial-guide", first)
        self.start("layout-followup", second, "--acceptance", "Keep 안내 visible")
        self.cli("checkpoint", "initial-guide", "--note", "안내 위치는 홈 본문",
                 "--next", "Check mobile")
        self.cli("checkpoint", "initial-guide", "--status", "complete", "--note", "Verified",
                 "--verification", "Mobile confirmed")
        second.rename(self.root / "moved")

        for query, expected in (
            ("  EVENTS-  ", ["initial-guide", "layout-followup"]),
            ("안내", ["initial-guide", "layout-followup"]),
            ("LAYOUT", ["layout-followup"]),
            ("Add Settings", ["initial-guide", "layout-followup"]),
            ("missing", []),
        ):
            with self.subTest(query=query):
                results = self.cli("list", "--query", query)
                self.assertEqual(expected, [task["id"] for task in results])
                self.assertTrue(all("checkpoints" not in task for task in results))
        self.cli("list", "--query", "  ", error="Provide non-empty text")

    def test_discovery_handoff_requires_approved_build_ready_brief(self):
        repo = self.init_repo("project")
        self.state.mkdir()
        journal = self.state / "test.json"
        fixture = Fixture().begin().shortlist()
        fixture.add("finish", reason="inventory_exhausted")
        journal.write_text(json.dumps(fixture.journal), encoding="utf-8")
        source = ("--from-discovery", "test", "fixture")
        self.start("handoff", repo, *source, error="must be BUILD_READY")

        fixture.approve("product_selection", "fixture")
        brief = fixture.plan().candidates["fixture"]["brief"]
        fixture.approve("brief_approval", brief["digest"])
        fixture.lock()
        fixture.approve("experiment_execution", "t1")
        fixture.start()
        fixture.event("evidence", rows=[sample("direct", kind="product_behavior", level=4, experiment_id="t1")])
        fixture.result()
        fixture.event("build_ready", rationale="Fixture", unresolved_critical_contradictions=[])
        journal.write_text(json.dumps(fixture.journal), encoding="utf-8")
        self.start("handoff", repo, *source, error="Development approval is required")
        self.assertEqual([], self.cli("list"))

        fixture.approve("development", brief["digest"])
        journal.write_text(json.dumps(fixture.journal), encoding="utf-8")
        original = journal.read_bytes()
        self.start("handoff", repo, *source)
        self.assertEqual({"run": "test", "candidate": "fixture", "brief_locator": brief["body"]["locator"],
                          "brief_digest": brief["digest"]}, self.cli("view", "handoff")["discovery"])
        self.assertEqual(original, journal.read_bytes())

        initial_risk = fixture.run().candidates["fixture"]["assumptions"]["problem"]
        fixture.event("assumption", item={**initial_risk, "id": "new-risk"})
        journal.write_text(json.dumps(fixture.journal), encoding="utf-8")
        self.start("new-handoff", repo, *source, error="must be BUILD_READY")
        self.assertEqual(["handoff"], [task["id"] for task in self.cli("list")])
