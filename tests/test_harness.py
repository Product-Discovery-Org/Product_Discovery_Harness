from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from engine import POLICY, ROOT, Run
from evidence import Invalid
from fixture_data import START, Fixture, alternative, candidate, card, mark, sample
from pdh import report
from test_focus import FocusFixture


class DiscoveryTests(unittest.TestCase):
    def test_one_local_case_can_be_reported_before_shortlist_gates(self):
        f = Fixture(max_rounds=1).begin().source_setup(rows=[sample("p1"), sample("foreign", segment="US customer")])
        fields = {"hypothesis_id": "problem", "signal": "problem", "question": "Does this recur?",
                  "target": "Another operator doing this task", "advance_if": "A second operator reports the loss",
                  "stop_if": "Existing process covers the full task"}
        with self.assertRaisesRegex(Invalid, "current, dated customer behavior"):
            f.event("validation_lead", evidence_ids=["foreign"], **fields)
        run = f.event("validation_lead", evidence_ids=["p1"], **fields)
        self.assertEqual([], run.shortlist())
        self.assertTrue(all(status == "HOLD" for status in run.candidates["fixture"]["gates"].values()))
        f.event("disposition", outcome="HOLD", code="insufficient_evidence", reason="Need a second source",
                evidence_ids=["p1"])
        run = f.add("finish", reason="round_budget")
        lead, = run.next(START)["validation_leads"]
        self.assertEqual(["p1"], lead["evidence_ids"])
        output = report(run, ["fixture/p1"])
        self.assertIn("우선 검증 후보", output)
        self.assertIn("[p1](https://example.invalid/p1)", output)
        self.assertEqual(1, output.count(fields["question"]))
        self.assertEqual("prepare_focus", run.next(START)["recommended_action"]["task"])
        self.assertIn("최종 후보 0개", report(run))
        parked = f.event("research_priority", outcome="PARK", reason="Route no longer available",
                         reopen_if="A second operator is reachable")
        self.assertEqual([], parked.next(START)["validation_leads"])

    def test_domestic_audit_cannot_be_skipped(self):
        f = Fixture().begin().source_setup()
        with self.assertRaisesRegex(Invalid, "Blocked stage"):
            f.audit()
        with self.assertRaisesRegex(Invalid, "eight domestic"):
            f.compete(channels={})

    def test_next_shows_pending_reinforcement_for_held_candidate(self):
        for max_rounds, task in ((2, "scan"), (1, "finish")):
            with self.subTest(task=task):
                f = Fixture(max_rounds=max_rounds, min_candidates_per_round=1).begin().source_setup()
                f.event("disposition", outcome="HOLD", code="insufficient_evidence", reason="Need detail",
                        evidence_ids=[])
                run = f.event("research_priority", outcome="CHECK_ONCE", reason="Check a recent case",
                              question="What did the customer do?", target="Public interview",
                              reopen_if="An independent customer describes the task")
                step = run.next(START)
                self.assertEqual(task, step["task"])
                self.assertEqual(["fixture"], step["reinforcement_options"])
                self.assertEqual("CHECK_ONCE", step["triage"]["fixture"]["outcome"])

    def test_new_research_events_upgrade_legacy_journals_on_successful_write(self):
        for fixture in (Fixture(), FocusFixture()):
            with self.subTest(mode=fixture.journal["mode"]), TemporaryDirectory() as temp:
                fixture.begin().source_setup()
                journal = Path(temp) / "test.json"
                fixture.journal["created_at"] = (
                    datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
                for offset, event in enumerate(fixture.journal["events"]):
                    event["at"] = (datetime.fromisoformat(fixture.journal["created_at"])
                                   + timedelta(seconds=offset)).isoformat()
                journal.write_text(json.dumps(fixture.journal), encoding="utf-8")
                original = journal.read_bytes()
                cli = [sys.executable, "-B", str(ROOT / "scripts/pdh.py"), "--state-dir", temp]
                subprocess.run([*cli, "check", "test"], check=True, capture_output=True)

                self.assertEqual(original, journal.read_bytes())
                event_file = Path(temp) / "priority.json"
                priority = {"type": "research_priority", "candidate": "fixture",
                            "outcome": "PARK", "reason": "Need another participant"}
                event_file.write_text(json.dumps(priority), encoding="utf-8")
                rejected = subprocess.run([*cli, "apply", "test", str(event_file)], capture_output=True)
                self.assertNotEqual(0, rejected.returncode)
                self.assertEqual(original, journal.read_bytes())
                priority["reopen_if"] = "A participant can provide an observed case"
                event_file.write_text(json.dumps(priority), encoding="utf-8")
                subprocess.run([*cli, "apply", "test", str(event_file)], check=True, capture_output=True)
                updated = json.loads(journal.read_bytes())
                self.assertEqual("1.3", updated["schema"])
                self.assertEqual(fixture.journal["events"], updated["events"][:-1])
                self.assertEqual(fixture.journal["mode"], updated["mode"])
                subprocess.run([*cli, "check", "test"], check=True, capture_output=True)

    def test_legacy_export_refuses_an_event_budget_close_it_cannot_replay(self):
        f = Fixture(max_events=4).begin().source_setup()
        f.event("validation_lead", hypothesis_id="problem", signal="problem",
                question="Does this recur?", target="Another operator", advance_if="Another case",
                stop_if="Existing process works", evidence_ids=["p1"])
        f.add("finish", reason="event_budget")
        with TemporaryDirectory() as temp:
            source = Path(temp) / "state"
            source.mkdir()
            (source / "test.json").write_text(json.dumps(f.journal), encoding="utf-8")
            destination = Path(temp) / "legacy"
            command = [sys.executable, "-B", str(ROOT / "scripts/pdh.py"), "--state-dir", str(source),
                       "export-legacy", "test", "--output-dir", str(destination)]
            refused = subprocess.run(command, capture_output=True)
            self.assertNotEqual(0, refused.returncode)
            self.assertIn(b"Legacy replay would fail", refused.stderr)
            self.assertFalse((destination / "test.json").exists())

    def test_legacy_export_preserves_evidence_as_recorded_before_invalidation(self):
        f = Fixture().begin().source_setup()
        f.event("validation_lead", hypothesis_id="problem", signal="problem",
                question="Does this recur?", target="Another operator", advance_if="Another case",
                stop_if="Existing process works", evidence_ids=["p1"])
        f.compete()
        f.mine()
        f.event("invalidate", id="p1", reason="The original source was withdrawn")
        f.journal["schema"] = "1.3"

        with TemporaryDirectory() as temp:
            source = Path(temp) / "state"
            source.mkdir()
            journal = source / "test.json"
            journal.write_text(json.dumps(f.journal), encoding="utf-8")
            original = journal.read_bytes()
            destination = Path(temp) / "legacy"
            cli = [sys.executable, "-B", str(ROOT / "scripts/pdh.py")]
            result = subprocess.run([*cli, "--state-dir", str(source), "export-legacy", "test",
                                     "--output-dir", str(destination)], capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)
            copied = json.loads((destination / journal.name).read_bytes())
            retained = [event for event in f.journal["events"] if event["type"] != "validation_lead"]
            self.assertEqual({**f.journal, "schema": "1.1", "events": retained}, copied)
            replayed = subprocess.run([*cli, "--state-dir", str(destination), "view", "test",
                                       "--candidate", "fixture"], check=True, capture_output=True)
            self.assertTrue(json.loads(replayed.stdout)["ledger"]["p1"]["invalidated"])
            self.assertEqual(original, journal.read_bytes())

    def test_foreign_existence_alone_is_not_a_disposition(self):
        f = Fixture().begin().source_setup()
        f.compete(foreign=[alternative(name="Overseas fixture", korean_usage=None, korean_access=None)])
        with self.assertRaisesRegex(Invalid, "overseas competitors"):
            f.event("disposition", outcome="STOP", code="foreign_competitor",
                    reason="Only overseas products exist", evidence_ids=["competitor"])

    def test_founder_fit_hold_or_fail_prevents_shortlist(self):
        for status in ("HOLD", "FAIL"):
            with self.subTest(status=status):
                f = Fixture().begin([candidate(founder_fit=status)]).shortlist()
                self.assertEqual([], f.run().shortlist())
                self.assertEqual("HOLD", f.run().candidates["fixture"]["status"])

    def test_single_problem_observation_is_insufficient(self):
        f = Fixture().begin().source_setup()
        f.compete()
        with self.assertRaisesRegex(Invalid, "At least two independent"):
            f.mine(problem_ids=["p1"])

    def test_unaccessed_synthetic_invalidated_and_resolved_cannot_support_current_problem(self):
        for changes, message in (({"accessed": False}, "Unaccessed"), ({"synthetic": True}, "Unaccessed"),
                                 ({"invalidated": True}, "Unaccessed"),
                                 ({"current_status": "resolved"}, "must be current"),
                                 ({"current_status": "unknown"}, "must be current")):
            with self.subTest(changes=changes):
                f = Fixture().begin().source_setup(rows=[
                    sample("p1"), sample("p2", **changes), sample("competitor", kind="official", level=1)])
                f.compete()
                with self.assertRaisesRegex(Invalid, message):
                    f.mine()

    def test_duplicate_original_url_or_group_is_not_counted_again(self):
        for changes in ({"url": "https://example.invalid/p1?utm_source=share#ref"},
                        {"independent_group": " P1 "}):
            with self.subTest(changes=changes):
                f = Fixture().begin().source_setup(rows=[
                    sample("p1"), sample("p2", **changes), sample("competitor", kind="official", level=1)])
                f.compete()
                with self.assertRaisesRegex(Invalid, "Duplicate original"):
                    f.mine()

    def test_scores_need_real_evidence_and_unknowns_remain_null(self):
        f = Fixture().begin().source_setup()
        f.compete()
        f.mine()
        scores = dict.fromkeys(POLICY["weights"])
        for value in (0, {"rating": 5, "anchor": "Fixture rating", "evidence_ids": []},
                      {"rating": 0, "anchor": "unknown", "evidence_ids": ["p1"]}):
            with self.subTest(value=value), self.assertRaises(Invalid):
                f.evaluate(scores={**scores, "pain": value})
        c = f.evaluate().candidates["fixture"]
        self.assertEqual({"known_points": 0, "coverage": 0, "total": None}, c["score"])

    def test_unknown_hard_gate_blocks_planning_despite_shortlist(self):
        f = Fixture().begin().source_setup()
        f.compete()
        f.mine()
        gates = mark(POLICY["hard_gates"])
        gates["no_fatal_constraint"] = {"status": "HOLD", "rationale": "Unconfirmed", "evidence_ids": []}
        f.evaluate(hard_gates=gates)
        f.audit()
        f.add("finish", reason="inventory_exhausted")
        self.assertEqual("HOLD", f.run().candidates["fixture"]["gates"]["G3"])
        with self.assertRaisesRegex(Invalid, "G3 HOLD"):
            f.plan()
        with self.assertRaisesRegex(Invalid, "hard gates"):
            f.approve("product_selection", "fixture")

    def test_reinforcement_requires_a_new_independent_origin_and_is_bounded(self):
        f = Fixture().begin().source_setup()
        f.compete()
        f.mine()
        f.evaluate()
        f.audit(critical_blockers=["Fixed research gap"])
        f.event("reinforce", gap="Research gap", target="Another independent source")
        with self.assertRaisesRegex(Invalid, "one targeted reinforcement"):
            f.event("reinforce", gap="Research gap", target="Third source")
        f.event("evidence", rows=[sample("repeat", independent_group="p1")])
        with self.assertRaisesRegex(Invalid, "new independent"):
            f.event("reopen", reason="Same person in another forum")
        f.event("evidence", rows=[sample("fresh")])
        f.event("reopen", reason="New independent report")
        f.compete()
        f.mine(problem_ids=["p1", "fresh"])
        c = f.evaluate().candidates["fixture"]
        self.assertEqual(2, c["reviews"])
        with self.assertRaisesRegex(Invalid, "Blocked stage"):
            f.evaluate()

    def test_review_rejects_changed_ledger_without_evaluation(self):
        f = Fixture().begin().source_setup()
        f.compete()
        f.mine()
        f.evaluate()
        f.event("evidence", rows=[sample("fresh")])
        with self.assertRaisesRegex(Invalid, "current evaluated evidence fingerprint"):
            f.audit()

    def test_same_candidate_key_cannot_reenter_a_new_round(self):
        f = Fixture(min_candidates_per_round=1).begin()
        f.event("disposition", outcome="PARKED", code="out_of_scope", reason="Fixture exclusion",
                evidence_ids=[])
        with self.assertRaisesRegex(Invalid, "Same market"):
            f.add("add_round", candidates=[candidate("renamed", market_key=" FIXTURE ")])

    def test_candidate_round_web_event_and_time_budgets(self):
        with self.assertRaisesRegex(Invalid, "Candidate budget"):
            Fixture().add("add_round", candidates=[candidate(f"c{i}") for i in range(9)])
        f = Fixture(max_rounds=1, min_candidates_per_round=1).begin()
        f.event("disposition", outcome="HOLD", code="budget", reason="fixture limit", evidence_ids=[])
        with self.assertRaisesRegex(Invalid, "Round budget"):
            f.add("add_round", candidates=[candidate("new")])
        f = Fixture(max_web_calls=1)
        f.add("reserve_web", count=1, purpose="Fixture request")
        with self.assertRaisesRegex(Invalid, "Web budget exceeded"):
            f.add("reserve_web", count=1, purpose="Overspend")
        self.assertEqual("web_budget", f.run().next(START)["reason"])
        f = Fixture(max_events=1).begin()
        with self.assertRaisesRegex(Invalid, "Event budget"):
            f.source_setup()
        self.assertEqual("event_budget", f.run().next(START)["reason"])
        self.assertEqual("time_budget", Fixture().run().next(START + timedelta(days=1))["reason"])

    def test_shortlist_can_end_with_zero_or_one_and_stops_at_two(self):
        for count in range(3):
            with self.subTest(count=count):
                members = [candidate(f"c{i}") for i in range(count)]
                f = Fixture().begin(members)
                for member in members:
                    f.shortlist(member["id"])
                if count == 2:
                    with self.assertRaisesRegex(Invalid, "shortlist cap"):
                        f.add("reserve_web", count=1, purpose="Unneeded search")
                finish = "shortlist_cap" if count == 2 else "inventory_exhausted"
                run = f.add("finish", reason=finish)
                self.assertEqual(count, len(run.shortlist()))
                self.assertIn(f"최종 후보 {count}개", report(run))

    def test_manual_mode_requires_user_market_selection(self):
        f = Fixture(mode="manual").begin().source_setup()
        f.compete()
        self.assertEqual("market_selection", f.run().next(START)["task"])
        with self.assertRaisesRegex(Invalid, "G1 HOLD"):
            f.mine()
        f.approve("market_selection", "fixture")
        f.mine()

    def test_job_management_initial_stage_exposes_domestic_regression_queries(self):
        f = Fixture().begin([candidate(name="취업 관리")])
        task = f.run().next(START)
        self.assertEqual("competition", task["task"])
        self.assertEqual(set(POLICY["domestic_channels"]), set(task["initial_queries"]))
        text = " ".join(query for rows in task["initial_queries"].values() for query in rows)
        for name in ("Jobopus", "직행", "무료 노션", "AI면접튜터", "꼬꼬면", "DevFit"):
            self.assertIn(name, text)


class ValidationTests(unittest.TestCase):
    def selected(self):
        f = Fixture().begin().shortlist()
        f.add("finish", reason="inventory_exhausted")
        return f

    def planned(self):
        f = self.selected()
        f.approve("product_selection", "fixture")
        c = f.plan().candidates["fixture"]
        f.approve("brief_approval", c["brief"]["digest"])
        return f

    def started(self):
        f = self.planned()
        f.lock()
        f.approve("experiment_execution", "t1")
        f.start()
        return f

    def test_autonomous_delegation_cannot_approve_product_or_external_action(self):
        f = self.selected()
        with self.assertRaisesRegex(Invalid, "Explicit, scoped user approval"):
            f.approve("product_selection", "fixture", actor="agent")
        with self.assertRaisesRegex(Invalid, "candidate ID"):
            f.approve("product_selection", "another")
        with self.assertRaisesRegex(Invalid, "locked test"):
            f.approve("customer_contact", "not-a-test")

    def test_contact_and_paid_test_need_own_approval(self):
        f = self.planned()
        f.lock(cost_krw=1000, contact_required=True)
        f.approve("experiment_execution", "t1")
        with self.assertRaisesRegex(Invalid, "customer contact"):
            f.start()
        f.approve("customer_contact", "t1")
        with self.assertRaisesRegex(Invalid, "paid experiment"):
            f.start()
        f.approve("paid_experiment", "t1")
        f.start()

    def test_locked_criteria_cannot_change_after_test_starts(self):
        f = self.started()
        with self.assertRaisesRegex(Invalid, "Test criteria are locked"):
            f.lock(success_min=0.5)
        with self.assertRaisesRegex(Invalid, "original criteria"):
            f.result(criteria_digest="different")

    def test_public_signals_cannot_make_build_ready(self):
        f = self.started()
        c = f.result(evidence_ids=["p1", "p2"]).candidates["fixture"]
        self.assertEqual("HOLD", c["tests"]["t1"]["result"]["outcome"])
        with self.assertRaisesRegex(Invalid, "real customer tests"):
            f.event("build_ready", rationale="Fixture", unresolved_critical_contradictions=[])
        with self.assertRaisesRegex(Invalid, "BUILD_READY"):
            f.approve("development", c["brief"]["digest"])

    def test_other_direct_data_does_not_validate_this_test(self):
        f = self.started()
        f.event("evidence", rows=[sample("direct", kind="product_behavior", level=4)])
        c = f.result().candidates["fixture"]
        self.assertEqual("HOLD", c["tests"]["t1"]["result"]["outcome"])

    def test_result_only_uses_observations_available_within_the_experiment(self):
        for observed, accessed in (("2026-11-30", "2026-12-01"), ("2026-12-02", "2026-12-02"),
                                   ("2026-12-01", "2026-12-02"), ("2026-12-01", "2026-11-30")):
            with self.subTest(observed=observed, accessed=accessed):
                f = self.started()
                f.event("evidence", rows=[sample("direct", kind="product_behavior", level=4,
                        experiment_id="t1", observed_at=observed, accessed_at=accessed)])
                self.assertEqual("HOLD", f.result().candidates["fixture"]["tests"]["t1"]["result"]["outcome"])

    def test_direct_workaround_can_validate_problem_behavior_only(self):
        for metric, level, outcome in (("problem_behavior", 3, "PASS"), ("problem_behavior", 2, "HOLD"),
                                       ("product_behavior", 3, "HOLD")):
            with self.subTest(metric=metric, level=level):
                f = self.planned()
                f.lock(metric_kind=metric)
                f.approve("experiment_execution", "t1")
                f.start()
                f.event("evidence", rows=[sample("direct", kind="observed_workaround", level=level,
                                                 experiment_id="t1")])
                self.assertEqual(outcome, f.result().candidates["fixture"]["tests"]["t1"]["result"]["outcome"])

    def test_new_critical_risk_needs_its_own_validation(self):
        for already_ready in (False, True):
            with self.subTest(already_ready=already_ready):
                f = self.started()
                f.event("evidence", rows=[sample("direct", kind="product_behavior", level=4, experiment_id="t1")])
                c = f.result().candidates["fixture"]
                decision = dict(rationale="All required results reviewed", unresolved_critical_contradictions=[])
                risk = dict(c["assumptions"]["problem"], id="new-risk")
                if already_ready:
                    f.event("build_ready", **decision)
                    unchanged = f.event("assumption", item=dict(risk, id="minor", critical=False))
                    self.assertEqual("BUILD_READY", unchanged.candidates["fixture"]["status"])
                pending = f.event("assumption", item=risk).candidates["fixture"]
                self.assertEqual(("SHORTLIST_READY", "HOLD"), (pending["status"], pending["gates"]["G6"]))
                with self.assertRaisesRegex(Invalid, "BUILD_READY"):
                    f.approve("development", c["brief"]["digest"])
                if not already_ready:
                    f.event("validation_decision", recommendation="HOLD", rationale="New risk is untested")
                    with self.assertRaisesRegex(Invalid, "critical assumption"):
                        f.event("build_ready", **decision)
                locked = f.event("lock_test", test_id="t2", scope="product", card=card(hypothesis_ids=["new-risk"]))
                criteria = locked.candidates["fixture"]["tests"]["t2"]["digest"]
                f.approve("experiment_execution", "t2")
                f.event("start_test", test_id="t2", criteria_digest=criteria)
                f.event("evidence", rows=[sample("second", kind="product_behavior", level=4,
                                                 experiment_id="t2", hypothesis_ids=["new-risk"])])
                f.event("result", test_id="t2", criteria_digest=criteria, sample_n=2, metric_value=1,
                        valid=True, raw_locator="Second observation", rationale="Rule met", evidence_ids=["second"])
                self.assertEqual("BUILD_READY", f.event("build_ready", **decision).candidates["fixture"]["status"])
                f.approve("development", c["brief"]["digest"])

    def test_invalidation_changes_current_result_and_preserves_replay_history(self):
        f = self.started()
        f.event("evidence", rows=[sample("direct", kind="product_behavior", level=4, experiment_id="t1")])
        f.result()
        f.event("invalidate", id="direct", reason="Source withdrawn")
        original = json.dumps(f.journal)
        for _ in range(2):
            run = Run(f.journal)
            c = run.candidates["fixture"]
            self.assertEqual("HOLD", run.test_action(c, "t1")["outcome"])
            self.assertEqual("PASS", next(e["outcome"] for e in run.decision_log if e["type"] == "result"))
            self.assertEqual(original, json.dumps(f.journal))

    def test_pivot_requires_valid_falsification(self):
        f = self.started()
        f.event("evidence", rows=[sample("direct", kind="product_behavior", level=4, experiment_id="t1")])
        f.result(metric_value=0.2)
        result = f.event("validation_decision", recommendation="PIVOT", rationale="Fixture falsification")
        self.assertEqual("FAIL", result.candidates["fixture"]["gates"]["G6"])
        self.assertEqual("PIVOT", result.decision_log[-1]["recommendation"])

    def test_full_path_with_fixture_direct_behavior_and_separate_development_approval(self):
        f = self.started()
        f.event("evidence", rows=[sample("direct", kind="product_behavior", level=4, experiment_id="t1")])
        c = f.result().candidates["fixture"]
        f.event("build_ready", rationale="Fixture", unresolved_critical_contradictions=[])
        self.assertEqual("BUILD_READY", f.run().candidates["fixture"]["status"])
        with self.assertRaisesRegex(Invalid, "approved development"):
            f.approve("deployment", "staging")
        f.approve("development", c["brief"]["digest"])
        f.approve("deployment", "staging")


class CliTests(unittest.TestCase):
    def test_cli_resume_checks_and_zero_candidate_report(self):
        with TemporaryDirectory() as directory:
            command = [sys.executable, str(ROOT / "scripts/pdh.py"), "--state-dir", directory]

            def cli(*args):
                return subprocess.run(command + list(args), cwd=ROOT, capture_output=True, text=True)

            self.assertEqual(0, cli("init", "zero").returncode)
            self.assertEqual("scan", json.loads(cli("next", "zero").stdout)["task"])
            self.assertEqual(0, cli("apply", "zero", "tests/fixtures/empty-round.json").returncode)
            self.assertNotEqual(0, cli("apply", "zero", "tests/fixtures/empty-round.json").returncode)
            self.assertEqual(0, cli("apply", "zero", "tests/fixtures/finish-inventory.json").returncode)
            self.assertEqual(2, json.loads(cli("check", "zero").stdout)["events"])
            self.assertIn("최종 후보 0개", cli("report", "zero").stdout)
            journal = Path(directory) / "zero.json"
            original = journal.read_bytes()
            self.assertNotEqual(0, cli("report", "zero", "--output", str(journal)).returncode)
            self.assertEqual(original, journal.read_bytes())
            output = Path(directory) / "report.md"
            self.assertEqual(0, cli("report", "zero", "--output", str(output)).returncode)
            self.assertIn("최종 후보 0개", output.read_text())
