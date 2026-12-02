"""Read focused research branches as one market without changing their gates."""
from engine import Run
from evidence import identifier, known, normalized, require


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
                entry.update(status=candidate["status"], gates=candidate["gates"], reason=candidate["reason"],
                             triage=run.research_triage(candidate))
                if run.shortlist():
                    shortlisted.append(run_id)
                if entry["status"] == "HOLD":
                    reviewed = branch.get("reviewed_results", [])
                    require(isinstance(reviewed, list) and all(identifier(key) and
                            "result" in candidate["tests"].get(key, {}) for key in reviewed),
                            "Reviewed results must identify completed tests on this branch")
                    task = run.next(run.now, reviewed_results=reviewed)
                    entry["resume_options"] = task["resume_options"]
                    entry["unstarted_experiments"] = [key for key, test in candidate["tests"].items()
                                                     if "started_at" not in test]
                    entry["followups"] = task["followup_actions"]
                    if "recommended_action" in task:
                        entry["recommended_action"] = task["recommended_action"]
            else:
                entry.update(status="CLOSED", reason=run.finished["reason"])
        entries.append(entry)

    action = {"task": "review_blockers" if any(row["status"] == "HOLD" for row in entries)
              else "branches_exhausted"}
    if shortlisted:
        action = {"task": "review_shortlist", "run": shortlisted[0]}
    elif review := next((row for row in entries if row.get("recommended_action", {}).get("task")
                         in {"request_approval", "start_test", "review_result"}), None):
        action = {"task": "review_followup", "run": review["run"], "action": review["recommended_action"]}
    else:
        for status, task in (("IN_PROGRESS", "continue_branch"), ("UNSTARTED", "start_branch")):
            match = next((row for row in entries if row["status"] == status), None)
            if match:
                action = {"task": task, "run": match["run"], "name": match["name"]}
                break
    if action["task"] in {"start_branch", "review_blockers"}:
        waiting = next((row for row in entries if row.get("recommended_action", {}).get("task") == "await_result"), None)
        if waiting:
            action = {"task": "review_followup", "run": waiting["run"], "action": waiting["recommended_action"]}
    return {"market": market, "target_shortlist": 1, "shortlisted_runs": shortlisted,
            "web_calls": sum(row["web_calls"] for row in entries), "branches": entries, "next": action}
