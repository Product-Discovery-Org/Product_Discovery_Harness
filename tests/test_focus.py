from datetime import timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from engine import FOCUS_CONFIG, POLICY, ROOT
from evidence import Invalid
from fixture_data import Fixture, START, alternative, candidate, card, sample
from pdh import report


def channel(outcome, evidence_ids=None):
    return {"query": "Fixture query", "finding": "Fixture result", "outcome": outcome,
            "evidence_ids": evidence_ids or []}


class FocusFixture(Fixture):
    def __init__(self, sessions=3):
        super().__init__(max_rounds=1, min_candidates_per_round=1, max_candidates_per_round=1,
                         max_candidates=1, max_shortlist=1, max_web_calls=82)
        self.journal.update(schema="1.2", mode="focus", focus={**FOCUS_CONFIG, "market": "Fixture niche",
                                                               "max_sessions": sessions})

    def assessment(self, unavailable=None, critical_unknowns=None, extra_critical=(), **changes):
        channels = {"web": channel("found", ["competitor"]), "manual": channel("no_match"),
                    "community": channel("inaccessible")}
        if unavailable:
            channels[unavailable] = channel("inaccessible")
        return self.compete(channels=channels, critical_channels=["web", "manual", *extra_critical],
                            critical_unknowns=critical_unknowns or [], **changes)

    def gap(self, key="recent-problem", **changes):
        return self.event("focus_gap", **{
            "id": key, "hypothesis_id": "problem", "kind": "customer",
            "question": "Does it happen more than once?", "method": "Find independent behavior records.",
            "advance_if": "Two current independent cases describe the same workflow.",
            "hold_if": "Only one case, or the customer segment remains unknown.",
            "evidence_ids": ["p1"], **changes})

    def close(self):
        return self.add("finish", reason="focus_review")

    def resume(self, gap="recent-problem"):
        return self.add("resume_focus", gap_id=gap, reason="Follow the recorded question")


class FocusTests(unittest.TestCase):
    def test_focus_accepts_one_market_and_parallel_customer_investigation(self):
        with self.assertRaises(Invalid):
            FocusFixture().begin([candidate("a"), candidate("b")])
        f = FocusFixture().begin().source_setup()
        self.assertEqual(["competition", "mine"], f.run().next(START)["parallel_tasks"])
        run = f.mine()
        self.assertEqual("PASS", run.candidates["fixture"]["gates"]["G2"])
        self.assertEqual(["competition"], run.next(START)["parallel_tasks"])

    def test_first_observation_changes_next_before_budget_or_finish(self):
        f = FocusFixture().begin()
        reserved = f.add("reserve_web", count=2, phase="customer", purpose="First source batch")
        self.assertNotIn("recommended_action", reserved.next(START))
        self.assertIsNone(reserved.research_progress()["first_decision"])

        f.source_setup()
        action = f.run().next(START)["recommended_action"]
        self.assertEqual("review_observations", action["task"])
        self.assertIn("p1", action["evidence_ids"])
        self.assertIsNone(f.run().research_progress()["first_decision"])

        locked = f.event("lock_test", test_id="pilot", scope="evidence_only",
                         card=card(metric_kind="problem_behavior", feature_ids=[], contact_required=True))
        self.assertEqual("request_approval", locked.next(START)["recommended_action"]["task"])
        progress = locked.research_progress()
        self.assertEqual(2, progress["first_decision"]["web_inputs"])
        self.assertEqual("lock_test", progress["first_decision"]["event"])
        self.assertEqual((1, 0, 0), tuple(progress[key] for key in
                         ("tests_locked", "tests_started", "tests_with_result")))

        parked = f.event("research_priority", outcome="PARK", reason="No reachable participants",
                         reopen_if="Eligible customer becomes reachable")
        self.assertEqual("close_parked_candidate", parked.next(START)["recommended_action"]["task"])

    def test_active_test_guidance_survives_approval_start_and_unrelated_events(self):
        f = FocusFixture().begin().source_setup()
        run = f.event("lock_test", test_id="pilot", scope="evidence_only",
                      card=card(metric_kind="problem_behavior", feature_ids=[], contact_required=True))
        digest = run.candidates["fixture"]["tests"]["pilot"]["digest"]
        partial = f.approve("experiment_execution", "pilot")
        self.assertEqual(["customer_contact"], partial.next(START)["recommended_action"]["missing_approvals"])
        ready = f.approve("customer_contact", "pilot")
        self.assertEqual("start_test", ready.next(START)["recommended_action"]["task"])
        f.event("start_test", test_id="pilot", criteria_digest=digest)
        self.assertEqual("await_result", f.gap().next(START)["recommended_action"]["task"])

    def test_research_pause_blocks_an_approved_but_unstarted_test(self):
        for status in ("PARK", "PARKED", "STOP"):
            with self.subTest(status=status):
                f = FocusFixture().begin().source_setup()
                locked = f.event("lock_test", test_id="pilot", scope="evidence_only", card=card(feature_ids=[]))
                criteria = locked.candidates["fixture"]["tests"]["pilot"]["digest"]
                f.approve("experiment_execution", "pilot")
                if status == "PARK":
                    f.event("research_priority", outcome=status, reason="Pause", reopen_if="New evidence")
                else:
                    f.event("disposition", outcome=status, reason="Pause", code="fatal_constraint",
                            evidence_ids=["competitor"])
                with self.assertRaisesRegex(Invalid, "paused research"):
                    f.event("start_test", test_id="pilot", criteria_digest=criteria)
                if status == "PARK":
                    f.gap(test_id="pilot")
                    f.close()
                    f.resume()
                    f.event("start_test", test_id="pilot", criteria_digest=criteria)

    def test_first_decision_measures_from_creation_across_resume(self):
        f = FocusFixture().begin().source_setup()
        f.gap()
        f.close()
        f.resume()
        run = f.event("disposition", outcome="HOLD", code="insufficient_evidence", reason="Missing participant",
                      evidence_ids=[])
        first = run.research_progress()["first_decision"]
        self.assertEqual((run.now - START).total_seconds(), first["elapsed_seconds"])

    def test_report_keeps_distinct_evidence_for_a_shared_lead_and_gap_question(self):
        f = FocusFixture().begin().source_setup()
        f.event("validation_lead", hypothesis_id="problem", signal="problem", evidence_ids=["p1"],
                question="Does it happen more than once?", target="Accessible source",
                advance_if="Second independent case", stop_if="Existing tools suffice")
        f.gap(evidence_ids=["p1", "p2"])
        run = f.close()
        output = report(run, ["fixture/p1", "fixture/p2"])
        self.assertEqual(1, output.count("Does it happen more than once?"))
        for key in ("p1", "p2"):
            self.assertEqual(1, output.count(f"https://example.invalid/{key}"))
        self.assertNotIn("https://example.invalid", report(run))

    def test_triage_requires_a_specific_check_and_parks_after_that_session(self):
        f = FocusFixture().begin().source_setup()
        f.gap(stop_if="Direct records show that the existing method resolves the task.")
        f.gap("different-question", question="Is this also true elsewhere?")
        f.close()
        fields = {"outcome": "CHECK_ONCE", "reason": "Need one independent observation",
                  "question": "Does it happen more than once?", "target": "A named public thread",
                  "gap_id": "recent-problem", "reopen_if": "A new independent dated observation"}
        with self.assertRaisesRegex(Invalid, "reachable target"):
            f.event("research_priority", **{**fields, "target": "unknown"})
        with self.assertRaisesRegex(Invalid, "registered follow-up question"):
            f.event("research_priority", **{**fields, "gap_id": "different-question"})
        selected = f.event("research_priority", **fields)
        self.assertEqual("CHECK_ONCE", selected.next(START)["triage"]["fixture"]["outcome"])
        self.assertEqual(["recent-problem"], [row["id"] for row in selected.next(START)["followup_actions"]])
        self.assertEqual("A named public thread", selected.next(START)["triage"]["fixture"]["target"])
        self.assertNotIn("A named public thread", report(selected))
        self.assertIn("중단 조건", report(selected))
        self.assertEqual("CHECK_ONCE", f.resume().next(START)["triage"]["fixture"]["outcome"])
        ended = f.close()
        self.assertEqual("PARK", ended.next(START)["triage"]["fixture"]["outcome"])
        self.assertEqual([], ended.next(START)["followup_actions"])
        self.assertIn("A new independent dated observation", report(ended))
        with self.assertRaisesRegex(Invalid, "unused focus gap"):
            f.event("research_priority", **fields)

    def test_triage_refines_after_both_gates_and_drops_on_supported_stop(self):
        f = FocusFixture().begin().source_setup()
        f.mine()
        run = f.assessment()
        self.assertEqual("REFINE", run.next(START)["triage"]["fixture"]["outcome"])
        self.assertEqual("evaluate", run.next(START)["task"])
        f = FocusFixture().begin().source_setup()
        f.assessment(domestic=[alternative(coverage="full")])
        f.event("disposition", outcome="STOP", code="domestic_task_solved",
                reason="Fixture competitor covers the exact task", evidence_ids=["competitor"])
        ended = f.add("finish", reason="round_budget")
        drop = ended.next(START)["triage"]["fixture"]
        self.assertEqual(("DROP", ["competitor"]), (drop["outcome"], drop["evidence_ids"]))
        self.assertIn("드랍", report(ended))

    def test_explicit_park_keeps_reopen_condition_and_removes_automatic_followup(self):
        f = FocusFixture().begin().source_setup()
        f.gap()
        f.close()
        run = f.event("research_priority", outcome="PARK", reason="No reachable participants",
                      reopen_if="Two eligible contacts are available", gap_id="recent-problem")
        step = run.next(START)
        self.assertEqual("PARK", step["triage"]["fixture"]["outcome"])
        self.assertEqual(["recent-problem"], step["resume_options"])
        self.assertEqual([], step["followup_actions"])
        self.assertIn("Two eligible contacts are available", report(run))
        resumed = f.resume()
        self.assertNotIn("research_priority", resumed.candidates["fixture"])

    def test_focus_lead_requires_a_matching_gap_and_an_available_session(self):
        for sessions, registered, expected in ((3, False, "PARK"), (1, True, "PARK"), (3, True, "CHECK_ONCE")):
            with self.subTest(sessions=sessions, registered=registered):
                f = FocusFixture(sessions=sessions).begin().source_setup()
                f.event("validation_lead", hypothesis_id="problem", signal="problem",
                        question="Does it happen more than once?", target="Private contact",
                        advance_if="Independent case found", stop_if="Existing option resolves the task",
                        evidence_ids=["p1"])
                f.gap(question="Does it happen more than once?" if registered else "Another question?")
                run = f.close()
                step = run.next(START)
                self.assertEqual(expected, step["triage"]["fixture"]["outcome"])
                if expected == "CHECK_ONCE":
                    self.assertIn(step["triage"]["fixture"]["gap_id"], step["resume_options"])
                self.assertEqual(1, len(step["validation_leads"]))
                self.assertNotIn("Private contact", report(run))

    def test_unstarted_card_without_resume_slot_is_not_an_inferred_check(self):
        f = FocusFixture(sessions=1).begin().source_setup()
        f.event("lock_test", test_id="pilot", scope="evidence_only",
                card=card(metric_kind="problem_behavior", feature_ids=[], contact_required=True,
                          recruitment="Private recruitment list"))
        f.gap(test_id="pilot")
        run = f.close()
        step = run.next(START)
        self.assertEqual("PARK", step["triage"]["fixture"]["outcome"])
        self.assertEqual([], step["resume_options"])
        self.assertEqual("request_approval", step["followup_actions"][0]["task"])
        self.assertNotIn("Private recruitment list", report(run))

    def test_access_failure_in_peripheral_channel_does_not_block_recommendation(self):
        f = FocusFixture().begin().source_setup()
        f.mine()
        run = f.assessment()
        self.assertEqual("PASS", run.candidates["fixture"]["gates"]["G1"])
        self.assertIn("app_store", run.candidates["fixture"]["unchecked_competition_channels"])
        self.assertEqual("evaluate", run.next(START)["task"])
        f.evaluate()
        self.assertEqual("SHORTLIST_READY", f.audit().candidates["fixture"]["status"])

    def test_material_gap_blocks_recommendation_despite_independent_customers(self):
        f = FocusFixture().begin().source_setup()
        f.assessment(unavailable="app_store", extra_critical=["app_store"],
                     critical_unknowns=["Direct app may already solve the task"])
        f.mine()
        state = f.run().next(START)
        self.assertEqual(["app_store"], state["competition_gaps"]["critical_channels"])
        self.assertEqual(["Direct app may already solve the task"], state["competition_gaps"]["critical_unknowns"])
        self.assertEqual({"G1": "HOLD", "G2": "PASS"}, state["gates"])
        with self.assertRaisesRegex(Invalid, "Blocked stage"):
            f.evaluate()
        with self.assertRaisesRegex(Invalid, "cannot be downgraded"):
            f.assessment()
        f.gap(kind="competition")
        self.assertEqual([], f.close().shortlist())

    def test_unknown_domestic_coverage_keeps_gate_held(self):
        f = FocusFixture().begin().source_setup()
        run = f.assessment(domestic=[alternative(coverage="unknown")])
        self.assertEqual("HOLD", run.candidates["fixture"]["gates"]["G1"])
        self.assertEqual(["Fixture substitute"], run.next(START)["competition_gaps"]["unverified_domestic"])

    def test_month_precision_does_not_invent_date_or_upgrade_resolved_feedback(self):
        rows = [sample("p1", observed_at=None, observed_month="2026-11"),
                sample("p2"), sample("competitor", kind="official", level=1)]
        f = FocusFixture().begin().source_setup(rows=rows)
        self.assertEqual("PASS", f.mine().candidates["fixture"]["gates"]["G2"])
        self.assertIsNone(f.run().candidates["fixture"]["ledger"]["p1"]["observed_at"])
        rows[0]["current_status"] = "resolved"
        f = FocusFixture().begin().source_setup(rows=rows)
        with self.assertRaisesRegex(Invalid, "current"):
            f.mine()
        with self.assertRaises(ValueError):
            FocusFixture().begin().source_setup(rows=[sample("p1", observed_at=None, observed_month="2026-13")])

    def test_invalidation_clears_g2_even_if_competition_is_still_pending(self):
        f = FocusFixture().begin().source_setup()
        f.mine()
        c = f.event("invalidate", id="p1", reason="Fixture complaint was resolved").candidates["fixture"]
        self.assertEqual("HOLD", c["status"])
        self.assertEqual("HOLD", c["gates"]["G2"])
        f.gap(evidence_ids=[])
        f.close()
        f.resume()
        with self.assertRaisesRegex(Invalid, "invalidated"):
            f.mine()

    def test_focus_still_rejects_duplicate_experiences(self):
        f = FocusFixture().begin().source_setup(rows=[sample("p1"), sample("p2", independent_group="p1")])
        with self.assertRaisesRegex(Invalid, "Duplicate original"):
            f.mine()

    def test_customer_web_budget_is_protected_by_phase_caps(self):
        f = FocusFixture().begin()
        with self.assertRaisesRegex(Invalid, "Specify a focus web phase"):
            f.add("reserve_web", count=1, purpose="No phase")
        with self.assertRaisesRegex(Invalid, "phase budget exceeded"):
            f.add("reserve_web", count=19, phase="competition", purpose="Too much")
        run = f.add("reserve_web", count=18, phase="competition", purpose="Competition sources")
        left = run.next(START)["web_by_phase_remaining"]
        self.assertEqual(0, left["competition"])
        self.assertEqual(36, left["customer"])

    def test_report_zero_with_followup_and_protected_test(self):
        f = FocusFixture().begin().source_setup()
        test = card(metric_kind="problem_behavior", feature_ids=[], contact_required=True)
        f.event("lock_test", test_id="initial", scope="evidence_only", card=test)
        f.gap(key="web-alternative")
        f.gap(test_id="initial")
        run = f.close()
        self.assertEqual([], run.shortlist())
        self.assertIn("최종 후보 0개", report(run))
        self.assertIn("Does it happen more than once?", report(run))
        self.assertIn("승인 대기", report(run))
        step = run.next(START)["recommended_action"]
        self.assertEqual(("request_approval", "initial"), (step["task"], step["test_id"]))
        self.assertEqual(["experiment_execution", "customer_contact"], step["missing_approvals"])
        approved = f.approve("experiment_execution", "initial")
        self.assertEqual(["customer_contact"], approved.next(START)["recommended_action"]["missing_approvals"])
        with self.assertRaisesRegex(Invalid, "customer contact"):
            f.event("start_test", test_id="initial",
                    criteria_digest=run.candidates["fixture"]["tests"]["initial"]["digest"])

    def test_report_matches_session_cap_with_or_without_a_followup(self):
        for sessions in (1, 2):
            for has_gap in (False, True):
                with self.subTest(sessions=sessions, has_gap=has_gap):
                    f = FocusFixture(sessions=sessions).begin().source_setup()
                    if has_gap:
                        f.gap()
                        run = f.close()
                    else:
                        f.event("disposition", outcome="HOLD", code="insufficient_evidence",
                                reason="Fixture evidence gap", evidence_ids=[])
                        run = f.add("finish", reason="round_budget")
                    self.assertEqual(["recent-problem"] if sessions == 2 and has_gap else [],
                                     run.next(START)["resume_options"])
                    content = report(run)
                    self.assertEqual(sessions == 1, "추가 집중 조사는 새 실행에서 진행하세요" in content)
                    self.assertEqual(sessions == 2 and not has_gap, "같은 실행에서 이어갈 수 있습니다" in content)
                    self.assertEqual(has_gap, "Does it happen more than once?" in content)

    def test_report_shows_cumulative_phase_inputs_and_public_followup_sources(self):
        f = FocusFixture().begin().source_setup()
        f.event("evidence", rows=[sample("private", url=None, locator="private interview notes"),
                                  sample("interview", kind="customer_interview", level=3),
                                  sample("invalidated")])
        f.add("reserve_web", phase="customer", count=3, purpose="Initial customer sources")
        f.gap()
        f.close()
        f.resume()
        f.add("reserve_web", phase="customer", count=2, purpose="New customer sources")
        f.add("reserve_web", phase="followup", count=1, purpose="Confirm original source")
        f.gap(key="new-gap", evidence_ids=["p1", "private", "interview", "invalidated"])
        f.event("invalidate", id="invalidated", reason="Fixture source withdrawn")
        run = f.close()
        self.assertNotIn("Invented observation", report(run))
        content = report(run, ["fixture/p1", "fixture/interview", "fixture/invalidated"])
        self.assertIn("웹 입력 누적 6개 · 이번 세션 3개", content)
        self.assertIn("단계별 웹 입력 누적 · 초기 탐색 0개 · 경쟁 0개 · 고객 5개 · 후속 1개", content)
        self.assertIn("[p1](https://example.invalid/p1) · 2026-12-01", content)
        self.assertIn("Invented observation", content)
        self.assertIn("관련 근거 private", content)
        self.assertIn("관련 근거 interview", content)
        self.assertNotIn("invalidated", content)
        self.assertNotIn("private interview notes", content)
        self.assertNotIn("https://example.invalid/interview", content)
        self.assertNotIn("https://example.invalid/invalidated", content)

    def test_evidence_only_result_can_arrive_after_pause_and_support_g2(self):
        f = FocusFixture().begin().source_setup(rows=[sample("p1"), sample("competitor", kind="official", level=1)])
        f.assessment()
        test = card(metric_kind="problem_behavior", feature_ids=[], contact_required=True)
        locked = f.event("lock_test", test_id="initial", scope="evidence_only", card=test)
        criteria = locked.candidates["fixture"]["tests"]["initial"]["digest"]
        f.gap(test_id="initial")
        f.close()
        f.event("research_priority", outcome="CHECK_ONCE", reason="Check observed behavior",
                question="Does it happen more than once?", target="Eligible participants",
                gap_id="recent-problem", reopen_if="New participants are reachable")
        f.approve("experiment_execution", "initial")
        approved = f.approve("customer_contact", "initial")
        self.assertEqual("start_test", approved.next(START)["followup_actions"][0]["task"])
        started = f.event("start_test", test_id="initial", criteria_digest=criteria)
        self.assertEqual("await_result", started.next(START)["followup_actions"][0]["task"])
        self.assertEqual("AWAIT_RESULT", started.next(START)["triage"]["fixture"]["outcome"])
        for key in ("interview-1", "interview-2"):
            f.event("evidence", rows=[sample(key, kind="customer_interview", level=3, experiment_id="initial")])
        result = f.event("result", test_id="initial", criteria_digest=criteria, sample_n=2,
                         metric_value=1, valid=True, raw_locator="Fixture notes", rationale="Fixture observed",
                         evidence_ids=["interview-1", "interview-2"])
        self.assertEqual("PASS", result.candidates["fixture"]["tests"]["initial"]["result"]["outcome"])
        step, = result.next(START)["followup_actions"]
        self.assertEqual(("review_result", "PASS"), (step["task"], step["outcome"]))
        self.assertEqual("REFINE", result.next(START)["triage"]["fixture"]["outcome"])
        self.assertEqual("HOLD", result.candidates["fixture"]["gates"]["G2"])
        f.resume()
        run = f.mine(problem_ids=["interview-1", "interview-2"], workaround_ids=["interview-1"])
        self.assertEqual("PASS", run.candidates["fixture"]["gates"]["G2"])
        self.assertEqual([], run.shortlist())

    def test_started_test_without_priority_reports_waiting(self):
        f = FocusFixture().begin().source_setup()
        f.event("validation_lead", hypothesis_id="problem", signal="problem",
                question="Does it happen more than once?", target="Private contact",
                advance_if="Independent case found", stop_if="Existing option resolves the task",
                evidence_ids=["p1"])
        locked = f.event("lock_test", test_id="pilot", scope="evidence_only",
                         card=card(metric_kind="problem_behavior", feature_ids=[], contact_required=True))
        f.gap(test_id="pilot")
        f.close()
        f.approve("experiment_execution", "pilot")
        f.approve("customer_contact", "pilot")
        digest = locked.candidates["fixture"]["tests"]["pilot"]["digest"]
        started = f.event("start_test", test_id="pilot", criteria_digest=digest)
        self.assertEqual("AWAIT_RESULT", started.next(START)["triage"]["fixture"]["outcome"])
        self.assertIn("결과 대기", report(started))
        held = f.event("result", test_id="pilot", criteria_digest=digest, sample_n=0, metric_value=0,
                       valid=False, raw_locator="Fixture notes", rationale="No eligible observations",
                       evidence_ids=[])
        self.assertEqual("PARK", held.next(START)["triage"]["fixture"]["outcome"])
        self.assertEqual("review_result", held.next(START)["followup_actions"][0]["task"])

    def test_legacy_export_preserves_experiment_events_without_overwriting(self):
        f = FocusFixture().begin().source_setup()
        f.event("validation_lead", hypothesis_id="problem", signal="problem",
                question="Does it happen more than once?", target="Eligible participants",
                advance_if="Independent case found", stop_if="Existing option resolves the task",
                evidence_ids=["p1"])
        locked = f.event("lock_test", test_id="pilot", scope="evidence_only",
                         card=card(metric_kind="problem_behavior", feature_ids=[], contact_required=True))
        f.gap(test_id="pilot")
        f.close()
        f.event("research_priority", outcome="CHECK_ONCE", reason="Check observed behavior",
                question="Does it happen more than once?", target="Eligible participants",
                gap_id="recent-problem", reopen_if="New participants are reachable")
        f.approve("experiment_execution", "pilot")
        f.approve("customer_contact", "pilot")
        digest = locked.candidates["fixture"]["tests"]["pilot"]["digest"]
        f.event("start_test", test_id="pilot", criteria_digest=digest)
        f.event("result", test_id="pilot", criteria_digest=digest, sample_n=0, metric_value=0,
                valid=False, raw_locator="Fixture notes", rationale="No eligible observations", evidence_ids=[])
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "state"
            source.mkdir()
            journal = source / "test.json"
            f.journal["schema"] = "1.3"
            journal.write_text(json.dumps(f.journal), encoding="utf-8")
            original = journal.read_bytes()
            cli = [sys.executable, "-B", str(ROOT / "scripts/pdh.py"), "--state-dir", str(source),
                   "export-legacy", "test", "--output-dir"]
            refused = subprocess.run([*cli, str(source)], capture_output=True)
            self.assertNotEqual(0, refused.returncode)
            destination = root / "legacy"
            subprocess.run([*cli, str(destination)], check=True, capture_output=True)
            exported = destination / journal.name
            projection = json.loads(exported.read_bytes())
            expected_events = [event for event in f.journal["events"]
                               if event["type"] not in {"validation_lead", "research_priority"}]
            self.assertEqual({**f.journal, "schema": "1.2", "events": expected_events}, projection)
            refused = subprocess.run([*cli, str(destination)], capture_output=True)
            self.assertNotEqual(0, refused.returncode)
            self.assertEqual(projection, json.loads(exported.read_bytes()))
            self.assertEqual(original, journal.read_bytes())

    def test_resumed_competition_fills_only_the_missing_channel(self):
        f = FocusFixture().begin().source_setup()
        f.assessment(unavailable="app_store", extra_critical=["app_store"])
        f.mine()
        f.gap(kind="competition")
        f.close()
        f.resume()
        run = f.compete(channels={"app_store": channel("found", ["competitor"])},
                        critical_channels=["web", "manual", "app_store"], critical_unknowns=[])
        self.assertEqual("PASS", run.candidates["fixture"]["gates"]["G1"])
        self.assertEqual("PASS", run.candidates["fixture"]["gates"]["G2"])
        self.assertEqual("found", run.candidates["fixture"]["competition"]["channels"]["web"]["outcome"])

    def test_resume_preserves_gates_evidence_and_search_history(self):
        f = FocusFixture(sessions=2).begin().source_setup()
        f.assessment()
        f.add("reserve_web", count=4, phase="competition", purpose="Captured competitors")
        f.gap()
        f.close()
        with self.assertRaisesRegex(Invalid, "recorded follow-up"):
            f.resume("invented")
        run = f.resume()
        self.assertEqual("PASS", run.candidates["fixture"]["gates"]["G1"])
        self.assertIn("p1", run.candidates["fixture"]["ledger"])
        self.assertEqual(0, run.session_web_calls)
        self.assertEqual(4, run.web_calls)
        self.assertEqual(4, run.focus_sessions[0]["web_by_phase"]["competition"])
        self.assertEqual(["mine"], run.next(START)["parallel_tasks"])
        f.gap("new-gap")
        f.close()
        with self.assertRaisesRegex(Invalid, "session cap"):
            f.resume("new-gap")

    def test_resume_does_not_reuse_same_gap_or_reassess_unchanged_evidence(self):
        f = FocusFixture().begin().source_setup()
        f.assessment()
        f.mine()
        f.evaluate()
        f.audit(critical_blockers=["New observation needed"])
        f.gap()
        f.close()
        run = f.resume()
        self.assertIn("new independent origin", run.next(START)["blocker"])
        with self.assertRaisesRegex(Invalid, "new independent"):
            f.evaluate()
        f.event("evidence", rows=[sample("new-press", kind="official", level=1)])
        with self.assertRaisesRegex(Invalid, "new independent"):
            f.evaluate()
        f.event("evidence", rows=[sample("new-source")])
        self.assertEqual("evaluate", f.run().next(START)["task"])
        f.close()
        with self.assertRaisesRegex(Invalid, "already received"):
            f.resume()

    def test_new_evidence_returns_pending_audit_to_evaluation_in_same_session(self):
        f = FocusFixture(sessions=1).begin().source_setup()
        f.assessment()
        f.mine()
        original = f.evaluate().candidates["fixture"]["fingerprint"]
        duplicate = f.event("evidence", rows=[sample("copy", url=sample("p1")["url"], independent_group="p1")])
        self.assertEqual("audit", duplicate.next(START)["task"])
        same_group = f.event("evidence", rows=[sample("same-group", independent_group="p1")])
        self.assertIn("new independent origin", same_group.next(START).get("blocker", ""))
        with self.assertRaisesRegex(Invalid, "new independent"):
            f.evaluate()
        new = f.event("evidence", rows=[sample("independent-source")])
        self.assertEqual("evaluate", new.next(START)["task"])
        evaluated = f.evaluate()
        self.assertNotEqual(original, evaluated.candidates["fixture"]["fingerprint"])
        with self.assertRaisesRegex(Invalid, "current evaluated evidence fingerprint"):
            f.audit(basis=original)
        approved = f.audit()
        self.assertEqual("SHORTLIST_READY", approved.candidates["fixture"]["status"])
        self.assertEqual([], approved.focus_sessions)

    def test_legacy_next_reports_access_block_instead_of_mine(self):
        f = Fixture().begin().source_setup()
        channels = {key: channel("no_match") for key in POLICY["domestic_channels"]}
        channels["community"] = channel("inaccessible")
        run = f.compete(channels=channels)
        self.assertEqual("competition_gap", run.next(START)["task"])
        with self.assertRaisesRegex(Invalid, "G1 HOLD"):
            f.mine()

    def test_saved_findings_can_be_applied_after_last_web_reservation(self):
        f = FocusFixture().begin().source_setup()
        for phase, count in FOCUS_CONFIG["web_by_phase"].items():
            f.add("reserve_web", phase=phase, count=count, purpose="Fixed web input")
        run = f.run()
        self.assertTrue(run.next(START + timedelta(seconds=20))["can_apply_saved_findings"])
        f.mine()
        f.assessment()
        self.assertEqual("evaluate", f.run().next(START)["task"])

    def test_cli_runs_focus_and_reopens_handoff(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cmd = [sys.executable, "-B", str(ROOT / "scripts/pdh.py"), "--state-dir", tmp]

            def cli(*args):
                return subprocess.run(cmd + list(args), cwd=ROOT, capture_output=True, text=True)

            self.assertNotEqual(0, cli("init", "no-market", "--mode", "focus").returncode)
            self.assertEqual(0, cli("init", "focus", "--mode", "focus", "--market", "Fixture niche").returncode)
            f = FocusFixture().begin().source_setup()
            f.gap()
            f.close()
            for event in f.journal["events"]:
                path = root / "event.json"
                path.write_text(json.dumps({key: v for key, v in event.items() if key != "at"}))
                run = cli("apply", "focus", str(path))
                self.assertEqual(0, run.returncode, run.stderr)
            self.assertEqual(0, cli("check", "focus").returncode)
            self.assertIn("Does it happen", cli("report", "focus").stdout)
            resume = cli("resume-focus", "focus", "--gap", "recent-problem", "--reason", "Fixture follow-up")
            self.assertEqual(0, resume.returncode, resume.stderr)
            self.assertIn("active_followup", resume.stdout)
