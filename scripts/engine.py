"""Replay and validate a Product Discovery Harness run."""
from datetime import datetime, timedelta
from pathlib import Path
import json

from evidence import (Invalid, digest, evidence_origins, identifier, known, new_origins, normalized,
                      problem_rows, require, usable, usable_rows, validate_row)

ROOT = Path(__file__).resolve().parent.parent
POLICY = json.loads((ROOT / "config/policy.json").read_text())
CONFIG = json.loads((ROOT / "config/discovery.json").read_text())
FOCUS_CONFIG = json.loads((ROOT / "config/focus.json").read_text())
FOCUS_PHASES = {"landscape", "competition", "customer", "followup"}
BASE_CRITICAL_CHANNELS = {"web", "manual"}
RESEARCH_EVENT_SCHEMA = "1.3"
RESEARCH_EVENTS = {"research_priority", "validation_lead"}
LEGACY_SCHEMAS = {"auto": "1.1", "manual": "1.1", "focus": "1.2"}
REPORT_FIELDS = POLICY["report_fields"]
PRESETS = json.loads((ROOT / "research/competition-presets.json").read_text())


def competition_queries(market):
    key = normalized(market)
    return next((item["initial_queries"] for item in PRESETS
                 if key in {normalized(alias) for alias in item["aliases"]}), {})
POST_DISCOVERY = {"approve", "plan", "lock_test", "start_test", "result", "build_ready", "assumption",
                  "failure", "evidence", "invalidate", "validation_decision", "research_priority"}
TERMINAL = {"SHORTLIST_READY", "HOLD", "PARKED", "STOP", "BUILD_READY"}
APPROVALS = {"market_selection", "product_selection", "brief_approval", "customer_contact",
             "experiment_execution", "paid_experiment", "development", "deployment"}
BLOCKING_DISPOSITIONS = {"HOLD", "PARKED", "STOP"}
TEST_APPROVAL_ERRORS = {
    "experiment_execution": "Explicit experiment approval required",
    "customer_contact": "Separate customer contact approval required",
    "paid_experiment": "Separate paid experiment approval required",
}


def stamp(value):
    time = datetime.fromisoformat(value)
    require(time.utcoffset() is not None, "Timestamp requires a timezone")
    return time


def validate_config(config):
    require(set(config) == set(CONFIG) and all(type(n) is int and n > 0 for n in config.values()),
            "Budget keys must match discovery.json and be positive integers")
    require(config["min_candidates_per_round"] <= config["max_candidates_per_round"] and
            config["max_shortlist"] <= 2 and config["max_reinforcements_per_candidate"] <= 1,
            "Invalid round bounds, shortlist cap or reinforcement cap")


def scorecard(scores, ledger):
    require(isinstance(scores, dict) and set(scores) == set(POLICY["weights"]), "All score dimensions required")
    points = 0
    coverage = 0
    for axis, weight in POLICY["weights"].items():
        item = scores[axis]
        if item is None:
            continue
        require(isinstance(item, dict) and set(item) == {"rating", "evidence_ids", "anchor"} and
                type(item["rating"]) is int and 0 <= item["rating"] <= 5 and known(item["anchor"]),
                f"{axis} must be null or a 0–5 rating with a concrete anchor")
        rows = usable_rows(ledger, item["evidence_ids"])
        if axis in {"pain", "demand"}:
            require(all(row["current_status"] != "resolved" for row in rows),
                    "Resolved complaints cannot support current pain or demand")
        if axis == "demand":
            require(any(row["level"] >= 2 and row["current_status"] == "current" for row in rows),
                    "Demand requires current customer problem evidence")
        if axis == "monetization":
            require(any(row["kind"] == "payment" for row in rows), "Unvalidated monetization stays null")
        points += weight * item["rating"] / 5
        coverage += weight
    return {"known_points": round(points, 2), "coverage": coverage,
            "total": round(points, 2) if coverage == 100 else None}


def checks(items, keys, ledger):
    require(isinstance(items, dict) and set(items) == set(keys), "Checks must match policy keys")
    for key, item in items.items():
        require(isinstance(item, dict) and set(item) == {"status", "rationale", "evidence_ids"} and
                item["status"] in {"PASS", "HOLD", "FAIL"} and known(item["rationale"]),
                f"Invalid check: {key}")
        if item["evidence_ids"] or item["status"] == "PASS":
            usable_rows(ledger, item["evidence_ids"])
    return all(item["status"] == "PASS" for item in items.values())


class ReplayError(Invalid):
    def __init__(self, number, cause):
        self.number = number
        super().__init__(f"Event {number}: {cause}")


class Run:
    def __init__(self, data):
        require(identifier(data["id"]), "Invalid run ID")
        self.mode = data["mode"]
        require(self.mode in LEGACY_SCHEMAS and data["schema"] in {LEGACY_SCHEMAS[self.mode], RESEARCH_EVENT_SCHEMA},
                "Unsupported journal schema or run mode; use a compatible PDH version")
        validate_config(data["budget"])
        self.budget = data["budget"]
        self.focus = data["focus"] if self.mode == "focus" else None
        self.focus_sessions = []
        if self.focus:
            require(known(self.focus["market"]), "Focus mode requires a market")
            limits = self.focus["web_by_phase"]
            require(set(limits) == FOCUS_PHASES and all(type(n) is int and n > 0 for n in limits.values()) and
                    sum(limits.values()) == self.budget["max_web_calls"],
                    "Focus phase budgets must add up to the session web budget")
            require(type(self.focus["max_sessions"]) is int and self.focus["max_sessions"] > 0,
                    "Focus mode requires a positive session cap")
            require(all(self.budget[key] == 1 for key in ("max_rounds", "max_candidates",
                        "min_candidates_per_round", "max_candidates_per_round", "max_shortlist")),
                    "Focus mode permits one candidate and one shortlist entry")
        self.web_by_phase = dict.fromkeys(FOCUS_PHASES, 0)
        self.session_web_calls = 0
        created_at = stamp(data["created_at"])
        self.start = created_at
        self.now = self.start
        self.candidates = {}
        self.rounds = 0
        self.web_calls = 0
        self.event_count = 0
        self.finished = None
        self.inventory_closed = False
        self.failure_log = []
        self.decision_log = []
        self.first_research_decision = None
        self.last_event = None
        for number, event in enumerate(data["events"], start=1):
            try:
                self.apply(event)
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                raise ReplayError(number, error) from error
            self.last_event = event
            if self.first_research_decision is None and event["type"] in {
                "disposition", "research_priority", "validation_lead", "lock_test",
            }:
                self.first_research_decision = {
                    "event": event["type"], "web_inputs": self.web_calls,
                    "elapsed_seconds": (self.now - created_at).total_seconds(),
                }

    def research_progress(self):
        tests = [test for c in self.candidates.values() for test in c["tests"].values()]
        return {
            "first_decision": self.first_research_decision,
            "tests_locked": len(tests),
            "tests_started": sum("started_at" in test for test in tests),
            "tests_with_result": sum("result" in test for test in tests),
            "candidates_stopped": sum(c["status"] == "STOP" for c in self.candidates.values()),
        }

    def shortlist(self):
        return [c for c in self.candidates.values() if c["status"] in {"SHORTLIST_READY", "BUILD_READY"}]

    def has_focus_session_slot(self):
        return len(self.focus_sessions) + 1 < self.focus["max_sessions"]

    def budget_stop(self, now):
        if self.event_count >= self.budget["max_events"]:
            return "event_budget"
        if self.session_web_calls >= self.budget["max_web_calls"]:
            return "web_budget"
        if now >= self.start + timedelta(minutes=self.budget["max_elapsed_minutes"]):
            return "time_budget"
        return None

    def apply(self, e):
        kind = e["type"]
        require(kind in ACTIONS, f"Unknown event: {kind}")
        now = stamp(e["at"])
        require(now >= self.now, "Event times must be chronological")
        self.now = now
        if self.finished:
            require(kind in POST_DISCOVERY or (self.focus and kind in {"focus_gap", "resume_focus"}),
                    "Discovery is closed")
        elif kind not in {"finish", "failure", "focus_gap"}:
            require(len(self.shortlist()) < self.budget["max_shortlist"] or
                    (self.mode == "manual" and kind in POST_DISCOVERY), "Finish at the shortlist cap")
            require(self.event_count < self.budget["max_events"], "Event budget exhausted")
            require(self.now < self.start + timedelta(minutes=self.budget["max_elapsed_minutes"]),
                    "Time budget exhausted")
            self.event_count += 1
        if kind in GLOBAL_ACTIONS:
            getattr(self, kind)(e)
            return
        cid = e.get("candidate")
        require(cid in self.candidates, "Unknown candidate")
        getattr(self, kind)(self.candidates[cid], e)

    def add_round(self, e):
        require(not self.finished and not self.inventory_closed, "Inventory is closed")
        require(self.budget_stop(self.now) not in {"web_budget", "time_budget"}, "Research budget exhausted")
        require(not any(c["status"] not in TERMINAL for c in self.candidates.values()),
                "Resolve the current round before opening another")
        require(len(self.shortlist()) < self.budget["max_shortlist"], "Shortlist cap reached")
        require(self.rounds < self.budget["max_rounds"], "Round budget exhausted")
        rows = e["candidates"]
        if self.focus:
            require(isinstance(rows, list) and len(rows) == 1, "Focus mode requires one market candidate")
        lower = self.budget["min_candidates_per_round"] if self.mode == "auto" else 1
        require(isinstance(rows, list) and len(rows) <= self.budget["max_candidates_per_round"] and
                len(self.candidates) + len(rows) <= self.budget["max_candidates"], "Candidate budget exceeded")
        if len(rows) < lower:
            require(known(e.get("exhausted_reason")), "Short round requires an inventory exhaustion reason")
            self.inventory_closed = True
        existing = {c["key"] for c in self.candidates.values()}
        for row in rows:
            cid = row["id"]
            require(identifier(cid) and cid not in self.candidates, "Candidate ID already used or invalid")
            for key in ("market_key", "name", "segment", "job", "founder_fit_rationale", "access_route"):
                require(known(row.get(key)), f"Candidate requires {key}")
            require(row["founder_fit"] in {"PASS", "HOLD", "FAIL"}, "Invalid founder fit")
            identity = normalized(row["market_key"])
            require(identity not in existing, "Same market cannot re-enter under a different ID")
            existing.add(identity)
            self.candidates[cid] = {
                "id": cid, "key": identity, "name": row["name"], "segment": row["segment"], "job": row["job"],
                "founder_fit": row["founder_fit"], "founder_fit_rationale": row["founder_fit_rationale"],
                "access_route": row["access_route"], "round": self.rounds + 1, "status": "ACTIVE",
                "stage": "COMPETITION", "gates": {f"G{i}": "HOLD" for i in range(1, 7)},
                "assumptions": {}, "ledger": {}, "approvals": [], "tests": {}, "reviews": 0,
                "reinforcements": 0, "fingerprint": None, "reason": None,
            }
        self.rounds += 1

    def reserve_web(self, e):
        count = e["count"]
        require(len(self.shortlist()) < self.budget["max_shortlist"], "Shortlist cap reached")
        require(type(count) is int and count > 0 and self.session_web_calls + count <= self.budget["max_web_calls"],
                "Web budget exceeded")
        require(known(e["purpose"]), "Reservation requires purpose")
        if self.focus:
            phase = e.get("phase")
            require(isinstance(phase, str) and phase in FOCUS_PHASES, "Specify a focus web phase")
            require(self.web_by_phase[phase] + count <= self.focus["web_by_phase"][phase],
                    f"Focus phase budget exceeded: {phase}")
            self.web_by_phase[phase] += count
        self.session_web_calls += count
        self.web_calls += count

    def assumption(self, c, e):
        item = e["item"]
        for key in ("id", "claim", "category", "impact", "uncertainty", "cheapest_test", "status"):
            require(known(item.get(key)), f"Assumption requires {key}")
        require(identifier(item["id"]) and item["id"] not in c["assumptions"], "Assumption ID already used")
        require(type(item["critical"]) is bool, "Assumption critical flag must be boolean")
        usable_rows(c["ledger"], item["evidence_ids"], allow_empty=True)
        c["assumptions"][item["id"]] = item
        if item["critical"] and c["status"] == "BUILD_READY":
            c.update(status="SHORTLIST_READY", stage="VALIDATE", reason=f"Untested critical assumption: {item['id']}")
            c["gates"].update(G5="HOLD", G6="HOLD")

    def evidence(self, c, e):
        require(isinstance(e["rows"], list) and e["rows"], "Supply evidence rows")
        for row in e["rows"]:
            validate_row(row, c["assumptions"])
            test = c["tests"].get(row["experiment_id"])
            if row["experiment_id"] is not None:
                require(test and "started_at" in test, "Experiment evidence must reference a started test")
            if self.finished:
                require(c["status"] in {"SHORTLIST_READY", "BUILD_READY"} or
                        (test and test["scope"] == "evidence_only"), "Discovery is closed for this candidate")
            require(row["id"] not in c["ledger"], "Evidence ID already used")
            c["ledger"][row["id"]] = row
        for row in e["rows"]:
            require(all(key in c["ledger"] and key != row["id"] for key in row["counter_evidence_ids"]),
                    "Unknown or self-linked counter-evidence ID")
        if (self.focus and c["status"] == "ACTIVE" and c["stage"] == "AUDIT" and
                evidence_origins(c["ledger"]) != c["review_sources"]):
            self.route_focus(c)

    def invalidate(self, c, e):
        key = e["id"]
        require(key in c["ledger"] and known(e["reason"]), "Invalidation requires an evidence ID and reason")
        c["ledger"][key] = {**c["ledger"][key], "invalidated": True}
        for test in c["tests"].values():
            result = test.get("result")
            if result and key in result["evidence_ids"]:
                test["result"] = {**result, "outcome": "HOLD"}
        if (c["stage"] in {"MINE", "EVALUATE", "AUDIT", "PLAN", "VALIDATE", "DECIDE", "COMPLETE"} or
                (self.focus and c["gates"]["G2"] == "PASS")):
            c["status"] = "HOLD"
            c["gates"] = {gate: "HOLD" for gate in c["gates"]}
            c["reason"] = e["reason"]
            self.save_disposition_basis(c)
        self.record(c, e)

    def competition(self, c, e):
        if self.focus:
            require(c["status"] == "ACTIVE" and c["stage"] in {"COMPETITION", "MINE", "EVALUATE"},
                    "Focus competition updates are allowed before evaluation")
        else:
            self.stage(c, "COMPETITION")
        channels = e["channels"]
        all_channels = set(POLICY["domestic_channels"])
        if self.focus:
            require(set(channels) <= all_channels, "Unknown domestic competition channel")
            channels = {**c.get("competition", {}).get("channels", {}), **channels}
        else:
            require(set(channels) == all_channels, "Complete the eight domestic channel searches")
        for item in channels.values():
            require(known(item.get("query")) and known(item.get("finding")) and
                    item["outcome"] in {"found", "no_match", "inaccessible"}, "Invalid channel result")
            usable_rows(c["ledger"], item["evidence_ids"], allow_empty=item["outcome"] != "found")
        require(all(isinstance(e[part], list) for part in ("domestic", "foreign")),
                "Competitor groups must be lists")
        names = set()
        for group in ("domestic", "foreign"):
            for item in e[group]:
                fields = ("name", "customer", "job", "features", "price_bm", "launch", "update",
                          "reviews_usage", "complaints_resolution", "advantage", "coverage")
                if group == "foreign":
                    fields += ("korean_usage", "korean_access")
                require(all(key in item for key in fields), "Competitor fields missing")
                require(known(item["name"]) and known(item["job"]) and
                        item["coverage"] in {"full", "partial", "none", "unknown"}, "Invalid competitor task map")
                require(normalized(item["name"]) not in names, "Duplicate competitor across groups")
                names.add(normalized(item["name"]))
                usable_rows(c["ledger"], item["evidence_ids"])
        require(e["domestic"] or known(e.get("no_domestic_reason")), "Explain missing domestic alternatives")
        c["competition"] = {"channels": channels, "domestic": e["domestic"], "foreign": e["foreign"]}
        if self.focus:
            critical = e["critical_channels"]
            require(isinstance(critical, list) and BASE_CRITICAL_CHANNELS <= set(critical) <= all_channels,
                    "Critical channels must include web and manual, with any market-specific channels")
            require(set(c.get("critical_channels", [])) <= set(critical),
                    "Previously critical channels cannot be downgraded")
            unknowns = e["critical_unknowns"]
            require(isinstance(unknowns, list) and all(known(item) for item in unknowns),
                    "Record unresolved material competitor questions")
            missing = sorted(key for key in critical if key not in channels or
                             channels[key]["outcome"] == "inaccessible")
            c.update({"critical_channels": sorted(set(critical)), "critical_unknowns": unknowns,
                      "missing_critical_channels": missing,
                      "unchecked_competition_channels": sorted(all_channels - set(channels))})
            complete = e["domestic"] and not missing and not unknowns and all(
                item["coverage"] != "unknown" for item in e["domestic"])
            c["gates"]["G1"] = "PASS" if complete else "HOLD"
            self.route_focus(c)
            return
        if e["domestic"] and all(item["outcome"] != "inaccessible" for item in channels.values()):
            if self.mode == "auto" or self.has_approval(c, "market_selection"):
                c["gates"]["G1"] = "PASS"
        c["stage"] = "MINE"

    def mine(self, c, e):
        if self.focus:
            require(c["status"] == "ACTIVE" and c["stage"] in {"COMPETITION", "MINE", "EVALUATE"},
                    "Focus mining is allowed before evaluation")
        else:
            self.stage(c, "MINE")
            require(c["gates"]["G1"] == "PASS", "G1 HOLD blocks mining")
        require(known(e["problem"]) and known(e["actual_workaround"]), "Record problem and actual workaround")
        hypothesis = e["hypothesis_id"]
        require(hypothesis in c["assumptions"], "Unknown problem hypothesis")
        problem_rows(c["ledger"], e["problem_ids"], hypothesis, c["segment"])
        rows = usable_rows(c["ledger"], e["workaround_ids"])
        require(all(row["kind"] in {"observed_workaround", "public_experience", "customer_interview"} and
                    row["current_status"] == "current" and hypothesis in row["hypothesis_ids"] and
                    known(row["segment"]) and normalized(row["segment"]) == normalized(c["segment"]) and
                    (row["observed_at"] or row.get("observed_month")) for row in rows),
                "Workaround needs current observed customer behavior")
        c["mining"] = {key: e[key] for key in
                       ("problem", "hypothesis_id", "problem_ids", "actual_workaround", "workaround_ids")}
        c["gates"]["G2"] = "PASS"
        if self.focus:
            self.route_focus(c)
        else:
            c["stage"] = "EVALUATE"

    def route_focus(self, c):
        if c["gates"]["G1"] != "PASS":
            c["stage"] = "COMPETITION"
        elif c["gates"]["G2"] != "PASS":
            c["stage"] = "MINE"
        else:
            c["stage"] = "EVALUATE"

    def evaluate(self, c, e):
        self.stage(c, "EVALUATE")
        require(c["gates"]["G2"] == "PASS", "G2 HOLD blocks evaluation")
        require(c["gates"]["G1"] == "PASS", "G1 HOLD blocks evaluation")
        sources = evidence_origins(c["ledger"])
        fingerprint = digest(sorted(sources))
        if c["reviews"]:
            require(fingerprint != c["fingerprint"] and self.review_new_origins(c),
                    "Repeated evaluation needs a new independent external origin")
        c["score"] = scorecard(e["scores"], c["ledger"])
        c["hard_pass"] = checks(e["hard_gates"], POLICY["hard_gates"], c["ledger"])
        require(isinstance(e["priority_assumptions"], list) and 1 <= len(e["priority_assumptions"]) <= 3
                and len(set(e["priority_assumptions"])) == len(e["priority_assumptions"]) and
                all(key in c["assumptions"] for key in e["priority_assumptions"]), "List 1–3 known risks")
        require(any(c["assumptions"][key]["critical"] for key in e["priority_assumptions"]),
                "Name at least one critical assumption")
        c.update({"evaluation": e, "fingerprint": fingerprint, "review_sources": sources,
                  "review_groups": {normalized(row["independent_group"]) for row in c["ledger"].values()
                                    if usable(row)},
                  "reviews": c["reviews"] + 1, "stage": "AUDIT"})
        if c["hard_pass"] and self.has_approval(c, "product_selection"):
            c["gates"]["G3"] = "PASS"

    def review_new_origins(self, c):
        ledger = c["ledger"]
        if self.focus and c.get("active_focus_gap"):
            gap = c["focus_gaps"][c["active_focus_gap"]]
            ledger = {key: row for key, row in ledger.items() if gap["hypothesis_id"] in row["hypothesis_ids"]}
            if gap["kind"] == "customer":
                ledger = {key: row for key, row in ledger.items() if row["level"] >= 2}
        return new_origins(ledger, c["review_sources"], c["review_groups"])

    def audit(self, c, e):
        self.stage(c, "AUDIT")
        require(e["basis"] == c["fingerprint"] == digest(sorted(evidence_origins(c["ledger"]))),
                "Audit requires the current evaluated evidence fingerprint")
        require(e["context"] in {"same_context", "separate_context"} and known(e["review_locator"]),
                "Document how the audit was performed")
        require(isinstance(e["unknowns"], list) and all(known(x) for x in e["unknowns"]),
                "List unresolved information")
        usable_rows(c["ledger"], e["counter_evidence_ids"], allow_empty=True)
        require(isinstance(e["critical_blockers"], list) and all(known(x) for x in e["critical_blockers"]),
                "List critical blockers")
        review_topics = {"original_access", "version_recency", "independence_duplicates",
                         "current_resolution", "competitor_job_coverage", "demand_scope",
                         "score_traceability", "counter_evidence_unknowns", "access_solo"}
        passed = checks(e["review"], review_topics, c["ledger"])
        shortlisted = checks(e["checks"], POLICY["shortlist_checks"], c["ledger"])
        c["audit"] = e
        fatal = c["evaluation"]["hard_gates"]["no_fatal_constraint"]["status"] == "FAIL"
        if passed and shortlisted and not e["critical_blockers"] and c["founder_fit"] == "PASS" and not fatal:
            domestic = c["competition"]["domestic"]
            require(domestic and c["gates"]["G1"] == "PASS", "Domestic competitor audit incomplete")
            require(all(item["coverage"] != "unknown" for item in domestic),
                    "Confirm task coverage of domestic alternatives")
            problem_rows(c["ledger"], c["mining"]["problem_ids"], c["mining"]["hypothesis_id"], c["segment"])
            require(len(self.shortlist()) < self.budget["max_shortlist"], "Shortlist cap reached")
            report = e["report"]
            require(set(report) == set(REPORT_FIELDS), "Shortlist requires the nine report fields")
            for field, item in report.items():
                require(set(item) == {"text", "evidence_ids"} and known(item["text"]),
                        f"Missing report field: {field}")
                usable_rows(c["ledger"], item["evidence_ids"],
                            allow_empty=field in {"bm_hypothesis", "one_liner", "minimum_validation",
                                                  "risks_unknowns", "differentiation_hypothesis"})
            c.update({"status": "SHORTLIST_READY", "stage": "PLAN", "report": report, "reason": None})
        else:
            c.update({"status": "HOLD", "reason": "Shortlist audit has unmet checks", "stage": "AUDIT"})
            self.save_disposition_basis(c)
        self.record(c, {"type": "shortlist_decision", "at": e["at"], "outcome": c["status"],
                        "basis": e["basis"], "reason": c["reason"], "critical_blockers": e["critical_blockers"]})

    def disposition(self, c, e):
        require(c["status"] == "ACTIVE", "Only an active candidate can be set aside")
        require(e["outcome"] in BLOCKING_DISPOSITIONS and known(e["reason"]), "Disposition requires a reason")
        codes = {"insufficient_evidence", "founder_fit", "fatal_constraint", "domestic_task_solved",
                 "valid_falsification", "out_of_scope", "budget"}
        require(e["code"] in codes, "Unsupported disposition reason (overseas competitors alone do not qualify)")
        rows = usable_rows(c["ledger"], e["evidence_ids"], allow_empty=e["outcome"] != "STOP")
        if e["outcome"] == "STOP":
            require(e["code"] in {"fatal_constraint", "domestic_task_solved", "valid_falsification"},
                    "STOP requires a strong decision basis")
            if e["code"] == "domestic_task_solved":
                if self.focus:
                    require(c["gates"]["G1"] == "PASS", "Resolve material competitor gaps before a focus STOP")
                domestic = c.get("competition", {}).get("domestic", [])
                require(any(item["coverage"] == "full" and set(item["evidence_ids"]) &
                            set(e["evidence_ids"]) for item in domestic),
                        "STOP requires evidence of actual domestic task coverage")
            if e["code"] == "valid_falsification":
                require(any(row["level"] >= 3 for row in rows), "Falsification requires direct evidence")
        c.update({"status": e["outcome"], "reason": e["reason"]})
        if e["outcome"] == "STOP":
            c["stop_evidence_ids"] = e["evidence_ids"]
        self.save_disposition_basis(c)
        self.record(c, e)

    def save_disposition_basis(self, c):
        c["held_sources"] = evidence_origins(c["ledger"])
        c["held_groups"] = {normalized(row["independent_group"]) for row in c["ledger"].values() if usable(row)}

    def reinforce(self, c, e):
        require(not self.focus, "Record a focus gap and review before continuing focused exploration")
        require(not self.finished and c["status"] == "HOLD" and c["held_sources"] is not None and
                c["reinforcements"] < self.budget["max_reinforcements_per_candidate"],
                "Only one targeted reinforcement for a held candidate")
        require(c["round"] == self.rounds and len(self.shortlist()) < self.budget["max_shortlist"],
                "Reinforcement must stay in the current round")
        require(known(e["gap"]) and known(e["target"]), "Record the precise gap and target source")
        c["reinforcements"] += 1
        c["reinforcement"] = {"gap": e["gap"], "target": e["target"]}

    def reopen(self, c, e):
        require(not self.focus, "Use resume-focus to continue a concluded focus session")
        require(not self.finished and c["status"] in {"HOLD", "PARKED", "STOP"} and
                c["round"] == self.rounds and len(self.shortlist()) < self.budget["max_shortlist"],
                "Only a set-aside candidate in the current round can re-enter")
        if c["status"] == "HOLD":
            require("reinforcement" in c, "Reserve targeted reinforcement first")
        else:
            require(c["reinforcements"] < self.budget["max_reinforcements_per_candidate"],
                    "Candidate re-entry budget exhausted")
            c["reinforcements"] += 1
        require(new_origins(c["ledger"], c["held_sources"], c["held_groups"]),
                "Candidate re-entry requires new independent external evidence")
        require(known(e["reason"]), "Record what changed")
        c.pop("reinforcement", None)
        c.pop("research_priority", None)
        c.update({"status": "ACTIVE", "stage": "COMPETITION", "reason": None})
        c["gates"].update({"G1": "HOLD", "G2": "HOLD", "G3": "HOLD"})
        self.record(c, e)

    def finish(self, e):
        require(not self.finished, "Discovery is already finished")
        reason = e["reason"]
        budget_reason = self.budget_stop(self.now)
        active = [c for c in self.candidates.values() if c["status"] == "ACTIVE"]
        if reason == "shortlist_cap":
            require(len(self.shortlist()) == self.budget["max_shortlist"], "Shortlist cap not met")
        elif reason == "focus_review":
            require(self.focus and any(c.get("focus_gaps") for c in self.candidates.values()),
                    "Focus review requires a recorded follow-up question")
        elif reason in {"event_budget", "web_budget", "time_budget"}:
            require(reason == budget_reason or
                    (reason == "web_budget" and self.session_web_calls == self.budget["max_web_calls"]),
                    "Declared budget still available")
        elif reason == "round_budget":
            require(not active and (self.rounds == self.budget["max_rounds"] or
                    len(self.candidates) == self.budget["max_candidates"]), "Round/candidate budget still available")
        elif reason == "inventory_exhausted":
            require(self.inventory_closed and not active, "Inventory has not been exhausted")
        else:
            raise Invalid("Invalid finish reason")
        for c in active:
            c.update({"status": "HOLD", "reason": f"Discovery finished: {reason}"})
            self.record(c, {**e, "outcome": "HOLD"})
        self.finished = {"at": e["at"], "reason": reason, "count": len(self.shortlist())}

    def focus_gap(self, c, e):
        require(self.focus and c["status"] in {"ACTIVE", "HOLD"}, "Follow-up applies to a live or held focus")
        require(identifier(e["id"]) and e["hypothesis_id"] in c["assumptions"], "Use a gap ID and known hypothesis")
        require(e["kind"] in {"competition", "customer", "counterevidence", "access"}, "Unknown evidence gap")
        require(all(known(e.get(field)) for field in ("question", "method", "advance_if", "hold_if")),
                "Record a question, method and criteria for both outcomes")
        require(normalized(e["advance_if"]) != normalized(e["hold_if"]), "Use distinct decision criteria")
        if "stop_if" in e:
            require(known(e["stop_if"]) and normalized(e["stop_if"]) not in
                    {normalized(e["advance_if"]), normalized(e["hold_if"])},
                    "Record a distinct stopping criterion")
        usable_rows(c["ledger"], e["evidence_ids"], allow_empty=True)
        test_id = e.get("test_id")
        if test_id is not None:
            test = c["tests"].get(test_id)
            require(test and test["scope"] == "evidence_only" and
                    e["hypothesis_id"] in test["card"]["hypothesis_ids"],
                    "Link an evidence-only test for this hypothesis")
        gaps = c.setdefault("focus_gaps", {})
        require(e["id"] not in gaps, "Focus gap ID already used")
        gaps[e["id"]] = e
        self.record(c, e)

    def resume_focus(self, e):
        require(self.focus and self.finished and self.finished["count"] == 0 and not self.shortlist() and
                self.has_focus_session_slot(),
                "Only a held focus can resume within its session cap")
        candidate = next(iter(self.candidates.values()), None)
        require(candidate and candidate["status"] == "HOLD", "Only a held focus candidate can resume")
        gap_id = e["gap_id"]
        require(gap_id in candidate.get("focus_gaps", {}) and known(e["reason"]),
                "Resume requires a recorded follow-up and reason")
        require(all(session["gap_id"] != gap_id for session in self.focus_sessions),
                "This follow-up already received a focus session")
        self.focus_sessions.append({**self.finished, "session_web_calls": self.session_web_calls,
                                    "web_by_phase": dict(self.web_by_phase), "gap_id": gap_id})
        self.finished = None
        self.start = self.now
        self.session_web_calls = 0
        self.web_by_phase = dict.fromkeys(FOCUS_PHASES, 0)
        self.event_count = 0
        priority = candidate.get("research_priority", {})
        if priority and (priority["outcome"] == "PARK" or priority.get("gap_id") != gap_id):
            candidate.pop("research_priority")
        candidate.update({"status": "ACTIVE", "reason": None, "active_focus_gap": gap_id})
        self.route_focus(candidate)
        self.record(candidate, e)

    def has_approval(self, c, action, scope=None):
        return any(item["action"] == action and (scope is None or item["scope"] == scope)
                   for item in c["approvals"])

    def approve(self, c, e):
        action = e["action"]
        require(action in APPROVALS and e["actor"] == "user" and known(e["user_message_ref"]) and
                known(e["scope"]), "Explicit, scoped user approval with message reference required")
        require(not self.has_approval(c, action, e["scope"]), "Approval already recorded")
        if action == "market_selection":
            require(e["scope"] == c["id"] and self.mode == "manual" and c["stage"] in {"COMPETITION", "MINE"},
                    "Market selection applies to manual G1")
            if c.get("competition", {}).get("domestic") and all(
                    item["outcome"] != "inaccessible" for item in c["competition"]["channels"].values()):
                c["gates"]["G1"] = "PASS"
        elif action == "product_selection":
            require(c["status"] == "SHORTLIST_READY" and c["hard_pass"] and
                    (self.mode == "manual" or self.finished), "Product selection needs audited G3 hard gates")
            require(e["scope"] == c["id"], "Product selection scope must be the candidate ID")
            c["gates"]["G3"] = "PASS"
        elif action == "brief_approval":
            self.stage(c, "VALIDATE")
            require(e["scope"] == c["brief"]["digest"], "Approve the recorded brief version")
            c["gates"]["G4"] = "PASS"
        elif action in {"customer_contact", "experiment_execution", "paid_experiment"}:
            require(e["scope"] in c["tests"] and "started_at" not in c["tests"][e["scope"]],
                    "Approval scope must be a locked test that has not started")
        elif action == "development":
            require(c["status"] == "BUILD_READY" and e["scope"] == c["brief"]["digest"],
                    "Development requires BUILD_READY and approval of the validated brief")
        elif action == "deployment":
            require(c["status"] == "BUILD_READY" and self.has_approval(c, "development", c["brief"]["digest"]),
                    "Deployment requires separately approved development")
        c["approvals"].append(e)
        self.record(c, e)

    def plan(self, c, e):
        self.stage(c, "PLAN")
        require(c["status"] == "SHORTLIST_READY" and c["gates"]["G3"] == "PASS" and
                self.has_approval(c, "product_selection", c["id"]),
                "G3 HOLD blocks Product Planner")
        brief = e["brief"]
        for key in ("locator", "journey"):
            require(known(brief[key]), f"Brief requires {key}")
        features = brief["features"]
        require(isinstance(features, dict) and 1 <= len(features) <= 3 and
                all(identifier(key) and known(value) for key, value in features.items()),
                "Brief requires 1–3 named features")
        require(isinstance(brief["excluded"], list) and brief["excluded"] and
                all(known(x) for x in brief["excluded"]), "Brief needs explicit exclusions")
        usable_rows(c["ledger"], brief["evidence_ids"])
        c["brief"] = {"body": brief, "digest": digest(brief)}
        c["stage"] = "VALIDATE"
        self.record(c, {**e, "brief_digest": c["brief"]["digest"]})

    def lock_test(self, c, e):
        early = e["scope"] == "evidence_only"
        if early:
            require(c["status"] in {"HOLD", "ACTIVE"}, "Evidence-only test is for a preliminary opportunity")
        else:
            require(c["status"] == "SHORTLIST_READY" and c["stage"] in {"VALIDATE", "DECIDE"} and
                    e["scope"] == "product" and c["gates"]["G4"] == "PASS",
                    "Locked product test requires an approved brief at G4")
        tid = e["test_id"]
        require(identifier(tid) and tid not in c["tests"], "Test criteria are locked and ID cannot be reused")
        require(sum(t["scope"] == e["scope"] for t in c["tests"].values()) < 3, "Use at most three tests per scope")
        card = e["card"]
        for key in ("segment", "recruitment", "denominator", "exclusions", "duration", "metric", "stop",
                    "validity", "owner", "method", "success_rule", "failure_rule"):
            require(known(card[key]), f"Test card requires {key}")
        require(type(card["n_min"]) is int and card["n_min"] > 0, "Sample minimum must be positive")
        require(type(card["cost_krw"]) is int and card["cost_krw"] >= 0, "Cost must be nonnegative")
        require(type(card["contact_required"]) is bool, "Specify customer contact requirement")
        require(type(card["success_min"]) in {float, int} and type(card["failure_max"]) in {float, int}
                and card["failure_max"] < card["success_min"], "Precommit distinct success/failure thresholds")
        require(card["metric_kind"] in {"problem_behavior", "product_behavior", "payment", "repeat_use"},
                "Unknown validation metric kind")
        hypotheses = card["hypothesis_ids"]
        require(isinstance(hypotheses, list) and 1 <= len(hypotheses) <= 3 and
                all(key in c["assumptions"] for key in hypotheses), "Test must link 1–3 known hypotheses")
        covered = {key for test in c["tests"].values() if test["scope"] == e["scope"]
                   for key in test["card"]["hypothesis_ids"]}
        require(len(covered | set(hypotheses)) <= 3, "Lock at most three distinct hypotheses per scope")
        require(isinstance(card["feature_ids"], list) and
                (not card["feature_ids"] if early else
                 set(card["feature_ids"]) <= set(c["brief"]["body"]["features"])), "Invalid test feature scope")
        c["tests"][tid] = {"scope": e["scope"], "card": card, "digest": digest(card), "locked_at": e["at"]}
        if not early:
            c["gates"]["G5"] = "PASS"
        self.record(c, {**e, "criteria_digest": digest(card)})

    @staticmethod
    def research_paused(c):
        return c["status"] in {"PARKED", "STOP"} or c.get("research_priority", {}).get("outcome") == "PARK"

    def missing_test_approvals(self, c, test_id):
        card = c["tests"][test_id]["card"]
        required = ["experiment_execution"]
        if card["contact_required"]:
            required.append("customer_contact")
        if card["cost_krw"]:
            required.append("paid_experiment")
        return [action for action in required if not self.has_approval(c, action, test_id)]

    def start_test(self, c, e):
        test_id = e["test_id"]
        test = c["tests"][test_id]
        require("started_at" not in test and stamp(e["at"]) > stamp(test["locked_at"]) and
                e["criteria_digest"] == test["digest"], "Test must start after the recorded criteria lock")
        require(test["scope"] == "evidence_only" or (c["gates"]["G4"] == "PASS" and c["gates"]["G5"] == "PASS"),
                "Product test gates are no longer valid")
        if test["scope"] == "evidence_only":
            require(not self.research_paused(c), "Reopen paused research before starting an evidence-only test")
        missing = self.missing_test_approvals(c, test_id)
        if missing:
            raise Invalid(TEST_APPROVAL_ERRORS[missing[0]])
        test["started_at"] = e["at"]
        self.record(c, e)

    def result(self, c, e):
        test = c["tests"][e["test_id"]]
        require("started_at" in test and stamp(e["at"]) >= stamp(test["started_at"]) and
                "result" not in test and e["criteria_digest"] == test["digest"],
                "Result must use the original criteria of a started test")
        require(type(e["sample_n"]) is int and e["sample_n"] >= 0 and
                type(e["metric_value"]) in {float, int} and type(e["valid"]) is bool and
                known(e["raw_locator"]) and known(e["rationale"]), "Result needs measurement and raw data")
        rows = usable_rows(c["ledger"], e["evidence_ids"], allow_empty=not e["valid"])
        card = test["card"]
        actual_kinds = {"problem_behavior": {"customer_interview", "observed_workaround", "product_behavior",
                                             "payment", "repeat_use"},
                        "product_behavior": {"product_behavior", "payment", "repeat_use"},
                        "payment": {"payment"}, "repeat_use": {"repeat_use"}}
        start_day = stamp(test["started_at"]).date().isoformat()
        result_day = self.now.date().isoformat()
        relevant = [r for r in rows if r["level"] >= 3 and r["experiment_id"] == e["test_id"] and
                    r["kind"] in actual_kinds[card["metric_kind"]] and
                    r["observed_at"] and known(r["segment"]) and
                    normalized(r["segment"]) == normalized(card["segment"]) and
                    start_day <= r["observed_at"] <= r["accessed_at"] <= result_day]
        actual = all(any(key in row["hypothesis_ids"] for row in relevant)
                     for key in card["hypothesis_ids"])
        outcome = "HOLD"
        if e["valid"] and e["sample_n"] >= card["n_min"] and actual:
            if e["metric_value"] >= card["success_min"]:
                outcome = "PASS"
            elif e["metric_value"] <= card["failure_max"]:
                outcome = "FAIL"
        test["result"] = {**e, "outcome": outcome}
        if test["scope"] == "product":
            c["stage"] = "DECIDE"
        self.record(c, test["result"])

    def build_ready(self, c, e):
        self.stage(c, "DECIDE")
        require(c["status"] == "SHORTLIST_READY" and c["hard_pass"] and
                all(c["gates"][f"G{i}"] == "PASS" for i in range(1, 6)), "G1–G5 must pass")
        require(known(e["rationale"]) and e["unresolved_critical_contradictions"] == [],
                "Resolve critical contradictions before BUILD")
        tests = [test for test in c["tests"].values() if test["scope"] == "product"]
        require(tests and all(test.get("result", {}).get("outcome") == "PASS" for test in tests),
                "BUILD requires completed successful real customer tests")
        for test in tests:
            usable_rows(c["ledger"], test["result"]["evidence_ids"])
        require(self.covers_build_scope(c, tests), "Validate every critical assumption and all in-scope features")
        c.update({"stage": "COMPLETE", "status": "BUILD_READY", "reason": None})
        c["gates"]["G6"] = "PASS"
        self.record(c, {**e, "outcome": "BUILD_READY"})

    @staticmethod
    def covers_build_scope(c, tests):
        hypotheses = {key for test in tests for key in test["card"]["hypothesis_ids"]}
        features = {key for test in tests if test["card"]["metric_kind"] != "problem_behavior"
                    for key in test["card"]["feature_ids"]}
        critical = {key for key, item in c["assumptions"].items() if item["critical"]}
        return critical <= hypotheses and set(c["brief"]["body"]["features"]) <= features

    def validation_decision(self, c, e):
        self.stage(c, "DECIDE")
        require(e["recommendation"] in {"HOLD", "PIVOT", "STOP"} and known(e["rationale"]),
                "Record a validation recommendation and rationale")
        tests = [test for test in c["tests"].values() if test["scope"] == "product"]
        if e["recommendation"] in {"PIVOT", "STOP"}:
            require(any(t.get("result", {}).get("outcome") == "FAIL" for t in tests),
                    "PIVOT or STOP requires a valid falsification")
        else:
            require(any(t.get("result", {}).get("outcome") != "PASS" for t in tests) or
                    not self.covers_build_scope(c, tests),
                    "HOLD requires insufficient or incomplete validation")
        c["gates"]["G6"] = "FAIL" if e["recommendation"] in {"PIVOT", "STOP"} else "HOLD"
        c["reason"] = e["rationale"]
        self.record(c, e)

    def failure(self, e):
        require(identifier(e["id"]) and all(item["id"] != e["id"] for item in self.failure_log),
                "Failure requires a unique ID")
        require(all(known(e[key]) for key in ("observed_issue", "reproduction", "consequence", "corrective_action")),
                "Failure log requires observed issue, reproduction, consequence and corrective action")
        self.failure_log.append(e)

    def stage(self, c, expected):
        require(c["stage"] == expected and c["status"] in {"ACTIVE", "SHORTLIST_READY"},
                f"Blocked stage: expected {expected}, found {c['stage']} / {c['status']}")

    def record(self, c, event):
        self.decision_log.append({**event, "candidate": c["id"]})

    def validation_lead(self, c, e):
        require(c["status"] in {"ACTIVE", "HOLD"} and "validation_lead" not in c,
                "An unresolved candidate can register one validation lead")
        require(c["founder_fit"] != "FAIL" and c.get("research_priority", {}).get("outcome") != "PARK",
                "An excluded candidate cannot be a validation lead")
        require(len(self.validation_leads()) < self.budget["max_shortlist"], "Validation lead cap reached")
        hypothesis = e.get("hypothesis_id")
        require(hypothesis in c["assumptions"] and all(known(e.get(key)) for key in
                ("question", "target", "advance_if", "stop_if")),
                "A lead needs a known hypothesis, reachable target, and both decision criteria")
        require(normalized(e["advance_if"]) != normalized(e["stop_if"]), "Use distinct decision criteria")
        rows = usable_rows(c["ledger"], e["evidence_ids"])
        kinds = {"problem": {"public_experience", "customer_interview"},
                 "workaround": {"observed_workaround", "public_experience", "customer_interview"}}
        require(e.get("signal") in kinds, "Lead signal must be a problem or an actual workaround")
        require(any(row["kind"] in kinds[e["signal"]] and row["level"] >= 2 and
                    row["current_status"] == "current" and (row["observed_at"] or row.get("observed_month")) and
                    known(row["segment"]) and normalized(row["segment"]) == normalized(c["segment"]) and
                    hypothesis in row["hypothesis_ids"] for row in rows),
                "A lead needs current, dated customer behavior for its segment and hypothesis")
        c["validation_lead"] = {key: e[key] for key in
                                ("hypothesis_id", "signal", "question", "target", "advance_if", "stop_if", "evidence_ids")}
        self.record(c, e)

    def current_validation_lead(self, c):
        lead = c.get("validation_lead")
        if (lead and c["status"] in {"ACTIVE", "HOLD"} and
                c.get("research_priority", {}).get("outcome") != "PARK" and
                all(usable(c["ledger"][key]) for key in lead["evidence_ids"])):
            return lead
        return None

    def validation_leads(self):
        return [{"candidate": c["id"], "name": c["name"], "segment": c["segment"], **lead}
                for c in self.candidates.values() if (lead := self.current_validation_lead(c))][
                    :self.budget["max_shortlist"]]

    def research_priority(self, c, e):
        require(c["status"] in {"ACTIVE", "HOLD", "PARKED"}, "Only an unresolved candidate can be prioritized")
        require(e["outcome"] in {"CHECK_ONCE", "PARK"} and known(e.get("reason")) and known(e.get("reopen_if")),
                "Record a research priority, reason and condition for reopening")
        if e["outcome"] == "CHECK_ONCE":
            require(c["status"] != "PARKED" and known(e.get("question")) and known(e.get("target")),
                    "One more check needs one question and a reachable target")
            if self.focus:
                gap_id = e.get("gap_id")
                require(gap_id in c.get("focus_gaps", {}) and self.has_focus_session_slot() and
                        all(session["gap_id"] != gap_id for session in self.focus_sessions),
                        "One more check needs an unused focus gap and session")
                require(e["question"] == c["focus_gaps"][gap_id]["question"],
                        "One more check must use the registered follow-up question")
            else:
                require(not self.finished and c["round"] == self.rounds and
                        c["reinforcements"] < self.budget["max_reinforcements_per_candidate"],
                        "One more check needs a reinforcement in the current round")
        usable_rows(c["ledger"], e.get("evidence_ids", []), allow_empty=True)
        c["research_priority"] = e
        self.record(c, e)

    def research_triage(self, c):
        priority = c.get("research_priority", {})
        status = c["status"]
        if status == "STOP":
            return {"outcome": "DROP", "reason": c["reason"], "evidence_ids": c["stop_evidence_ids"]}
        if status in {"SHORTLIST_READY", "BUILD_READY"} or (
                status == "ACTIVE" and c["stage"] in {"EVALUATE", "AUDIT"} and
                all(c["gates"][gate] == "PASS" for gate in ("G1", "G2"))):
            return {"outcome": "REFINE", "reason": "G1·G2 근거를 바탕으로 다음 단계 검토"}
        lead = self.current_validation_lead(c) if not priority else None
        completed = None
        if self.focus and status in {"ACTIVE", "HOLD"} and priority.get("outcome") != "PARK":
            for gap in c.get("focus_gaps", {}).values():
                if priority and gap["id"] != priority["gap_id"]:
                    continue
                test = c["tests"].get(gap.get("test_id"), {})
                result = test.get("result", {})
                if result.get("outcome") == "PASS" and all(
                        usable(c["ledger"][key]) for key in result["evidence_ids"]):
                    return {"outcome": "REFINE", "reason": "검증 결과를 반영해 남은 Gate 요건 검토",
                            "gap_id": gap["id"], "evidence_ids": result["evidence_ids"]}
                if "started_at" in test and not result:
                    return {"outcome": "AWAIT_RESULT", "reason": "시작한 검증의 관찰 결과 대기",
                            "gap_id": gap["id"]}
                if result and (not lead or (gap["hypothesis_id"], gap["question"]) ==
                               (lead["hypothesis_id"], lead["question"])):
                    completed = gap
        if priority.get("outcome") == "CHECK_ONCE" and status != "PARKED":
            if self.focus:
                gap = c["focus_gaps"][priority["gap_id"]]
                in_progress = status == "ACTIVE" and c.get("active_focus_gap") == gap["id"]
                if not completed and (in_progress or self.available_focus_gap(gap["id"])):
                    return {key: priority[key] for key in
                            ("outcome", "reason", "question", "target", "reopen_if", "gap_id")}
            elif not self.finished and c["round"] == self.rounds and (
                    "reinforcement" in c or c["reinforcements"] < self.budget["max_reinforcements_per_candidate"]):
                return {key: priority[key] for key in ("outcome", "reason", "question", "target", "reopen_if")}
        if lead and not self.focus and not self.finished and c["round"] == self.rounds and (
                "reinforcement" in c or c["reinforcements"] < self.budget["max_reinforcements_per_candidate"]):
            return {"outcome": "CHECK_ONCE", "reason": "국내 문제 또는 우회 행동과 다음 확인 경로가 기록됨",
                    **{key: lead[key] for key in ("question", "target", "evidence_ids")}}
        if not priority and not completed and self.focus and status in {"ACTIVE", "HOLD"}:
            for gap in c.get("focus_gaps", {}).values():
                if not self.available_focus_gap(gap["id"]):
                    continue
                if lead and (gap["hypothesis_id"], gap["question"]) == (lead["hypothesis_id"], lead["question"]):
                    return {"outcome": "CHECK_ONCE", "reason": "고객 근거와 실행 가능한 후속 질문이 기록됨",
                            "gap_id": gap["id"], **{key: lead[key] for key in ("question", "target", "evidence_ids")}}
                test = c["tests"].get(gap.get("test_id"))
                if status == "HOLD" and test and "result" not in test:
                    return {"outcome": "CHECK_ONCE", "reason": "확인할 고객 행동과 검증 카드가 기록됨",
                            "question": gap["question"], "target": test["card"]["recruitment"],
                            "reopen_if": "판단을 바꿀 실제 고객 관찰 확보", "gap_id": gap["id"]}
        if priority or completed or status in {"HOLD", "PARKED"}:
            reason = priority.get("reason") or c["reason"]
            if completed:
                reason = "검증 결과가 다음 검토 조건을 충족하지 못함"
            elif priority.get("outcome") == "CHECK_ONCE" or lead:
                reason = "사용할 수 있는 후속 질문 또는 조사 회차가 없음"
            return {"outcome": "PARK", "reason": reason,
                    "reopen_if": priority.get("reopen_if", "판단을 바꿀 새 독립 원문 또는 실제 고객 접근 경로 확인"),
                    "evidence_ids": priority.get("evidence_ids", [])}
        return None

    def available_focus_gap(self, gap_id):
        return self.has_focus_session_slot() and all(session["gap_id"] != gap_id for session in self.focus_sessions)

    def test_action(self, candidate, test_id):
        test = candidate["tests"][test_id]
        if "result" in test:
            return {"task": "review_result", "outcome": test["result"]["outcome"],
                    "result_digest": digest(test["result"])}
        if "started_at" in test:
            return {"task": "await_result"}
        missing = self.missing_test_approvals(candidate, test_id)
        return {"task": "request_approval" if missing else "start_test", "missing_approvals": missing}

    def focus_followup_actions(self, candidate, gaps, resume_options):
        resumable = set(resume_options)
        followups = []
        for gap in gaps:
            can_resume = gap["id"] in resumable
            test_id = gap.get("test_id")
            item = {key: gap[key] for key in
                    ("id", "hypothesis_id", "kind", "question", "method", "advance_if", "hold_if")}
            if "stop_if" in gap:
                item["stop_if"] = gap["stop_if"]
            item["can_resume"] = can_resume
            if test_id:
                item.update(test_id=test_id, **self.test_action(candidate, test_id))
            elif can_resume:
                item["task"] = "resume_focus"
            else:
                continue
            followups.append(item)
        linked = {gap.get("test_id") for gap in gaps}
        for key, test in candidate["tests"].items():
            if key not in linked and test["scope"] == "evidence_only" and "result" in test:
                followups.append({"test_id": key, "can_resume": False, **self.test_action(candidate, key)})
        return followups

    def early_research_action(self, candidate, reviewed_results, deferred_waits):
        if candidate.get("research_priority", {}).get("outcome") == "PARK":
            return {"task": "close_parked_candidate", "candidate": candidate["id"]}
        cards = [dict(candidate=candidate["id"], test_id=key, **self.test_action(candidate, key))
                 for key, test in reversed(candidate["tests"].items()) if test["scope"] == "evidence_only"]
        selected = self.next_card(cards, reviewed_results, deferred_waits)
        if selected:
            return selected
        event = self.last_event or {}
        if event.get("candidate") != candidate["id"]:
            return None
        if event["type"] == "validation_lead":
            lead = self.current_validation_lead(candidate)
            return {"task": "check_validation_lead", "candidate": candidate["id"], **lead}
        if event["type"] == "evidence":
            ids = [row["id"] for row in event["rows"]
                   if usable(candidate["ledger"][row["id"]]) and row["hypothesis_ids"]]
            if ids:
                return {"task": "review_observations", "candidate": candidate["id"], "evidence_ids": ids}
        return None

    @staticmethod
    def next_card(actions, reviewed_results, deferred_waits):
        for task in ("review_result", "start_test", "request_approval", "await_result"):
            for row in actions:
                if row["task"] != task:
                    continue
                if task == "review_result" and row["test_id"] in reviewed_results:
                    continue
                if task == "await_result" and row["test_id"] in deferred_waits:
                    continue
                return row
        return None

    def next(self, now, *, reviewed_results=(), deferred_waits=()):
        if self.finished:
            result = {"task": "review", "shortlist": [c["id"] for c in self.shortlist()], "finished": self.finished,
                      "triage": {c["id"]: self.research_triage(c) for c in self.candidates.values()},
                      "validation_leads": self.validation_leads()}
            if self.focus:
                candidate = next(iter(self.candidates.values()), None)
                result["followups"] = list(candidate.get("focus_gaps", {}).values()) if candidate else []
                result["resume_options"] = [gap["id"] for gap in result["followups"]
                                            if self.finished["count"] == 0 and candidate["status"] == "HOLD"
                                            and self.available_focus_gap(gap["id"])]
                result["followup_actions"] = []
                if candidate and candidate["status"] == "HOLD":
                    result["followup_actions"] = self.focus_followup_actions(
                        candidate, result["followups"], result["resume_options"])
                    if candidate.get("research_priority"):
                        triage = result["triage"][candidate["id"]]
                        result["followup_actions"] = [
                            row for row in result["followup_actions"] if row["task"] in {"await_result", "review_result"}
                            or row["id"] == triage.get("gap_id")]
                if candidate:
                    triage = result["triage"][candidate["id"]] or {}
                    actions = result["followup_actions"]
                    preferred = [row for row in actions if "id" in row and row["id"] == triage.get("gap_id")]
                    selected = self.next_card(preferred + actions, reviewed_results, deferred_waits)
                    if selected is None:
                        research = [row for row in actions if row["task"] == "resume_focus"]
                        selected = next((row for row in research if row["id"] == triage.get("gap_id")), None)
                        if selected is None and len(research) == 1:
                            selected = research[0]
                    if selected:
                        result["recommended_action"] = {"candidate": candidate["id"], **selected}
            elif result["validation_leads"] and not result["shortlist"]:
                lead = result["validation_leads"][0]
                result["recommended_action"] = {"task": "prepare_focus", **lead}
            return result
        if len(self.shortlist()) == self.budget["max_shortlist"]:
            return {"task": "finish", "reason": "shortlist_cap"}
        stop = self.budget_stop(now)
        if stop and stop != "web_budget":
            return {"task": "finish", "reason": stop}
        active = [c for c in self.candidates.values() if c["status"] == "ACTIVE"]
        held = [c["id"] for c in self.candidates.values() if c["round"] == self.rounds and
                c["status"] == "HOLD" and c["reinforcements"] < self.budget["max_reinforcements_per_candidate"] and
                c.get("research_priority", {}).get("outcome") != "PARK"]
        if active:
            c = active[0]
            if self.focus:
                return self.focus_next(c, stop, reviewed_results, deferred_waits)
            task = c["stage"].lower()
            if task == "mine" and c["gates"]["G1"] == "HOLD":
                competition = c.get("competition", {})
                channels = competition.get("channels", {})
                market_selectable = competition.get("domestic") and all(
                    item["outcome"] != "inaccessible" for item in channels.values())
                if self.mode == "manual" and market_selectable and not self.has_approval(c, "market_selection"):
                    task = "market_selection"
                else:
                    task = "competition_gap"
            result = {"task": task, "candidate": c["id"], "reinforcement_options": held,
                      "web_calls_remaining": self.budget["max_web_calls"] - self.session_web_calls}
            if triage := self.research_triage(c):
                result["triage"] = {c["id"]: triage}
            if task in {"competition", "competition_gap", "mine"} and (action := self.early_research_action(c, reviewed_results, deferred_waits)):
                result["recommended_action"] = action
            if task == "competition":
                result["initial_queries"] = competition_queries(c["name"]) or competition_queries(c["key"])
            elif task == "competition_gap":
                result["competition_gaps"] = {
                    "inaccessible_channels": sorted(key for key, item in channels.items()
                                                    if item["outcome"] == "inaccessible"),
                    "domestic_alternatives_missing": not competition.get("domestic"),
                }
            return result
        if stop == "web_budget":
            return {"task": "finish", "reason": stop}
        held_options = {"reinforcement_options": held}
        triage = {cid: decision for cid in held
                  if (decision := self.research_triage(self.candidates[cid])) and decision["outcome"] == "CHECK_ONCE"}
        if triage:
            held_options["triage"] = triage
        if self.inventory_closed:
            return {"task": "finish", "reason": "inventory_exhausted", **held_options}
        if self.rounds == self.budget["max_rounds"] or len(self.candidates) == self.budget["max_candidates"]:
            return {"task": "finish", "reason": "round_budget", **held_options}
        if self.focus:
            return {"task": "scan", "market": self.focus["market"], "candidate_slots": 1}
        return {"task": "scan", "round": self.rounds + 1,
                "candidate_slots": min(self.budget["max_candidates_per_round"],
                                       self.budget["max_candidates"] - len(self.candidates)),
                **held_options}

    def focus_next(self, c, stop, reviewed_results, deferred_waits):
        result = {"candidate": c["id"], "market": self.focus["market"],
                  "session": len(self.focus_sessions) + 1, "gates": {key: c["gates"][key] for key in ("G1", "G2")},
                  "web_by_phase_remaining": {key: limit - self.web_by_phase[key]
                                              for key, limit in self.focus["web_by_phase"].items()}}
        if triage := self.research_triage(c):
            result["triage"] = {c["id"]: triage}
        gap = c.get("active_focus_gap")
        if gap:
            result["active_followup"] = c["focus_gaps"][gap]
        if c["gates"]["G1"] != "PASS":
            result["competition_gaps"] = {
                "critical_channels": c.get("missing_critical_channels", sorted(BASE_CRITICAL_CHANNELS)),
                "critical_unknowns": c.get("critical_unknowns", []),
                "domestic_alternatives_missing": not c.get("competition", {}).get("domestic"),
                "unverified_domestic": [item["name"] for item in c.get("competition", {}).get("domestic", [])
                                        if item["coverage"] == "unknown"],
            }
        action = self.early_research_action(c, reviewed_results, deferred_waits)
        if action and action["task"] == "review_result":
            result["recommended_action"] = action
        if c["gates"]["G1"] == "PASS" and c["gates"]["G2"] == "PASS":
            if c["stage"] == "AUDIT":
                result["task"] = "audit"
                return result
            if not c["reviews"] or self.review_new_origins(c):
                result["task"] = "evaluate"
                return result
            result["blocker"] = "Re-evaluation needs a new independent origin for the active hypothesis"
        elif c["gates"]["G2"] != "PASS":
            result["parallel_tasks"] = ["competition", "mine"] if c["gates"]["G1"] != "PASS" else ["mine"]
        else:
            result["parallel_tasks"] = ["competition"]
        if stop == "web_budget":
            result.update(task="finish", reason=stop, can_apply_saved_findings=True)
        else:
            result["task"] = "focus_research"
            if action:
                result["recommended_action"] = action
        return result


GLOBAL_ACTIONS = {"add_round", "reserve_web", "finish", "failure", "resume_focus"}
ACTIONS = GLOBAL_ACTIONS | {"assumption", "evidence", "invalidate", "competition", "mine", "evaluate",
                           "audit", "disposition", "reinforce", "reopen", "approve", "plan", "lock_test",
                           "start_test", "result", "build_ready", "validation_decision", "focus_gap", "research_priority",
                           "validation_lead"}
