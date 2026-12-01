"""Invented records for transition testing. Never import them into a real run."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from engine import CONFIG, POLICY, Run

START = datetime(2026, 12, 1, tzinfo=timezone.utc)
TOPICS = ("original_access", "version_recency", "independence_duplicates", "current_resolution",
          "competitor_job_coverage", "demand_scope", "score_traceability", "counter_evidence_unknowns",
          "access_solo")


def candidate(cid="fixture", **changes):
    return {"id": cid, "market_key": cid, "name": cid, "segment": "fixture customer",
            "job": "Track an invented workflow", "founder_fit": "PASS",
            "founder_fit_rationale": "Fixture domain familiarity", "access_route": "Fixture group", **changes}


def sample(key, **changes):
    return {"id": key, "url": f"https://example.invalid/{key}", "locator": "fixture paragraph 1",
            "observed_at": "2026-12-01", "accessed_at": "2026-12-01", "segment": "fixture customer",
            "observation": "Invented observation", "level": 2, "hypothesis_ids": ["problem"],
            "limitations": "Fixture only", "counter_evidence_ids": [], "independent_group": key,
            "product_version": "fixture release", "kind": "public_experience", "accessed": True,
            "synthetic": False, "invalidated": False, "current_status": "current", "experiment_id": None,
            **changes}


def mark(keys, **overrides):
    return {key: {"status": "PASS", "rationale": "Fixture check", "evidence_ids": ["p1"], **overrides}
            for key in keys}


def alternative(**changes):
    return {"name": "Fixture substitute", "customer": "fixture customer", "job": "fixture job",
            "features": "fixture capability", "price_bm": None, "launch": None, "update": None,
            "reviews_usage": None, "complaints_resolution": None, "advantage": None,
            "coverage": "partial", "evidence_ids": ["competitor"], **changes}


def card(**changes):
    return {**dict.fromkeys(("recruitment", "denominator", "exclusions", "duration", "metric", "stop",
                            "validity", "owner", "method", "success_rule", "failure_rule"), "Fixed fixture rule"),
            "segment": "fixture customer", "metric_kind": "product_behavior", "n_min": 2,
            "success_min": 0.8, "failure_max": 0.4, "cost_krw": 0, "contact_required": False,
            "hypothesis_ids": ["problem"], "feature_ids": ["flow"], **changes}


class Fixture:
    def __init__(self, mode="auto", **budget):
        self.journal = {"schema": "1.1", "id": "test", "mode": mode,
                        "created_at": START.isoformat(), "budget": {**CONFIG, **budget}, "events": []}

    def run(self):
        return Run(deepcopy(self.journal))

    def add(self, event_type, **fields):
        offset = len(self.journal["events"]) + 1
        event = {"type": event_type, "at": (START + timedelta(seconds=offset)).isoformat(), **fields}
        journal = deepcopy(self.journal)
        journal["events"].append(event)
        run = Run(deepcopy(journal))
        self.journal = journal
        return run

    def event(self, event_type, cid="fixture", **fields):
        return self.add(event_type, candidate=cid, **fields)

    def approve(self, action, scope, cid="fixture", **changes):
        return self.event("approve", cid, action=action, **{"scope": scope, "actor": "user",
                          "user_message_ref": "fixture user message", **changes})

    def begin(self, rows=None):
        self.add("add_round", candidates=[candidate()] if rows is None else rows,
                 exhausted_reason="Fixed fixture inventory covered")
        return self

    def source_setup(self, cid="fixture", rows=None):
        self.event("assumption", cid, item={"id": "problem", "claim": "Fixture hypothesis",
                   "category": "value", "impact": "high", "uncertainty": "high", "evidence_ids": [],
                   "cheapest_test": "Fixed fixture", "status": "open", "critical": True})
        self.event("evidence", cid, rows=rows if rows is not None else [
            sample("p1"), sample("p2"), sample("competitor", kind="official", level=1)])
        return self

    def compete(self, cid="fixture", **changes):
        return self.event("competition", cid, **{
            "channels": {key: {"query": f"Fixture {key}", "finding": "Fixture query result",
                               "outcome": "found" if key == "web" else "no_match",
                               "evidence_ids": ["competitor"] if key == "web" else []}
                         for key in POLICY["domestic_channels"]},
            "domestic": [alternative()], "foreign": [], **changes})

    def mine(self, cid="fixture", **changes):
        return self.event("mine", cid, **{"problem": "Fixture problem", "hypothesis_id": "problem",
                          "problem_ids": ["p1", "p2"], "actual_workaround": "Fixture workaround",
                          "workaround_ids": ["p1"], **changes})

    def evaluate(self, cid="fixture", **changes):
        return self.event("evaluate", cid, **{"scores": dict.fromkeys(POLICY["weights"]),
                          "hard_gates": mark(POLICY["hard_gates"]),
                          "priority_assumptions": ["problem"], **changes})

    def audit(self, cid="fixture", **changes):
        return self.event("audit", cid, **{"context": "same_context", "review_locator": "fixture audit note",
                          "basis": self.run().candidates[cid]["fingerprint"], "unknowns": [],
                          "counter_evidence_ids": [], "critical_blockers": [], "review": mark(TOPICS),
                          "checks": mark(POLICY["shortlist_checks"]),
                          "report": {key: {"text": f"Fixture {key}", "evidence_ids": ["p1"]}
                                     for key in POLICY["report_fields"]}, **changes})

    def shortlist(self, cid="fixture"):
        self.source_setup(cid)
        self.compete(cid)
        self.mine(cid)
        self.evaluate(cid)
        self.audit(cid)
        return self

    def plan(self, **changes):
        return self.event("plan", brief={"locator": "fixture brief", "journey": "fixture core activity",
                          "features": {"flow": "fixture feature"}, "excluded": ["fixture extra"],
                          "evidence_ids": ["p1"], **changes})

    def lock(self, **changes):
        return self.event("lock_test", test_id="t1", scope="product", card=card(**changes))

    def start(self, **changes):
        return self.event("start_test", test_id="t1", **{
            "criteria_digest": self.run().candidates["fixture"]["tests"]["t1"]["digest"], **changes})

    def result(self, **changes):
        return self.event("result", test_id="t1", **{
            "criteria_digest": self.run().candidates["fixture"]["tests"]["t1"]["digest"],
            "sample_n": 2, "metric_value": 0.9, "valid": True, "raw_locator": "fixture results",
            "rationale": "Fixed fixture interpretation", "evidence_ids": ["direct"], **changes})
