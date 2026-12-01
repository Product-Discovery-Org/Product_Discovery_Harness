"""Read focused research branches as one market without changing their gates."""
from engine import Run
from evidence import identifier, known, normalized, require


def held_followups(run, candidate, task):
    resumable = set(task["resume_options"])
    followups = []
    for gap in task["followups"]:
        can_resume = gap["id"] in resumable
        test_id = gap.get("test_id")
        item = {key: gap[key] for key in
                ("id", "hypothesis_id", "kind", "question", "method", "advance_if", "hold_if")}
        item["can_resume"] = can_resume
        if test_id:
            test = candidate["tests"][test_id]
            item["test_id"] = test_id
            if "result" in test:
                item.update(task="review_result", outcome=test["result"]["outcome"])
            elif "started_at" in test:
                item["task"] = "await_result"
            else:
                missing = run.missing_test_approvals(candidate, test_id)
                item.update(task="request_approval" if missing else "start_test", missing_approvals=missing)
        elif can_resume:
            item["task"] = "resume_focus"
        else:
            continue
        followups.append(item)
    return followups


def market_tree(manifest, state_dir, read):
    market = manifest.get("market")
    branches = manifest.get("branches")
    require(known(market) and isinstance(branches, list) and branches, "Supply a market and ordered branches")
    seen = set()
    entries = []
    shortlisted = []
    for branch in branches:
        run_id = branch.get("run")
        label = branch.get("name")
        require(identifier(run_id) and known(label) and run_id not in seen,
                "Each tree branch needs a unique run ID and a name")
        seen.add(run_id)
        entry = {"run": run_id, "name": label, "status": "UNSTARTED", "web_calls": 0}
        path = state_dir / f"{run_id}.json"
        if path.exists():
            data = read(path)
            require(data["id"] == run_id, "Run ID does not match journal filename")
            run = Run(data)
            require(run.focus and normalized(run.focus["market"]) == normalized(market),
                    f"Branch {run_id} must be a focus run in this market")
            entry["web_calls"] = run.web_calls
            candidate = next(iter(run.candidates.values()), None)
            if not run.finished:
                entry["status"] = "IN_PROGRESS"
            elif candidate:
                entry.update(status=candidate["status"], gates=candidate["gates"], reason=candidate["reason"])
                if run.shortlist():
                    shortlisted.append(run_id)
                if entry["status"] == "HOLD":
                    task = run.next(run.now)
                    entry["resume_options"] = task["resume_options"]
                    entry["unstarted_experiments"] = [key for key, test in candidate["tests"].items()
                                                     if "started_at" not in test]
                    entry["followups"] = held_followups(run, candidate, task)
            else:
                entry.update(status="CLOSED", reason=run.finished["reason"])
        entries.append(entry)

    action = {"task": "review_blockers" if any(row["status"] == "HOLD" for row in entries)
              else "branches_exhausted"}
    if shortlisted:
        action = {"task": "review_shortlist", "run": shortlisted[0]}
    else:
        for status, task in (("IN_PROGRESS", "continue_branch"), ("UNSTARTED", "start_branch")):
            match = next((row for row in entries if row["status"] == status), None)
            if match:
                action = {"task": task, "run": match["run"], "name": match["name"]}
                break
    return {"market": market, "target_shortlist": 1, "shortlisted_runs": shortlisted,
            "web_calls": sum(row["web_calls"] for row in entries), "branches": entries, "next": action}
