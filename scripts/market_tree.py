"""Read focused research branches as one market without changing their gates."""
from engine import Run
from evidence import digest, identifier, known, normalized, require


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
            tests = candidate["tests"] if candidate else {}
            completed = {key for key, test in tests.items() if "result" in test}
            waiting = {key for key, test in tests.items() if "started_at" in test} - completed
            reviewed = branch.get("reviewed_results", {})
            # Old ID-only acknowledgments cannot identify a particular observation after restore.
            if isinstance(reviewed, list):
                require(all(identifier(key) for key in reviewed), "Invalid reviewed card ID")
                reviewed = dict.fromkeys(reviewed)
            require(isinstance(reviewed, dict) and all(identifier(key) for key in reviewed),
                    "reviewed_results must map card IDs to result digests")
            verified = {key for key in completed if key in reviewed and
                        digest(tests[key]["result"]) == reviewed[key]}
            deferred = branch.get("deferred_waits", [])
            require(isinstance(deferred, list) and all(identifier(key) for key in deferred),
                    "deferred_waits must be a list of card IDs")
            settings = {"reviewed_results": verified, "deferred_waits": waiting.intersection(deferred)}
            for field, stale in (("reviewed_results", reviewed.keys() - verified),
                                 ("deferred_waits", set(deferred) - waiting)):
                if stale:
                    entry.setdefault("stale_card_ids", {})[field] = sorted(stale)
            task = run.next(run.now, **settings)
            if "recommended_action" in task:
                recommendation = task["recommended_action"]
                entry["recommended_action"] = recommendation
                if recommendation["task"] == "await_result":
                    entry["recommended_action"] = {**recommendation, "guidance":
                        f"담당자가 관찰 중인지 확인하세요. 대기를 미루려면 이 가지의 deferred_waits에 {recommendation['test_id']}를 추가하세요."}
            if not run.finished:
                entry["status"] = "IN_PROGRESS"
            elif candidate:
                entry.update(status=candidate["status"], gates=candidate["gates"], reason=candidate["reason"],
                             triage=run.research_triage(candidate))
                if run.shortlist():
                    shortlisted.append(run_id)
                if entry["status"] == "HOLD":
                    entry["resume_options"] = task["resume_options"]
                    entry["unstarted_experiments"] = [key for key, test in candidate["tests"].items()
                                                     if "started_at" not in test]
                    entry["followups"] = task["followup_actions"]
            else:
                entry.update(status="CLOSED", reason=run.finished["reason"])
        entries.append(entry)

    action = {"task": "review_blockers" if any(row["status"] == "HOLD" for row in entries)
              else "branches_exhausted"}
    if shortlisted:
        action = {"task": "review_shortlist", "run": shortlisted[0]}
    else:
        for priority in ("review_result", "IN_PROGRESS", "start_test", "request_approval", "await_result", "UNSTARTED"):
            match = next((row for row in entries if row["status"] == priority or
                          row.get("recommended_action", {}).get("task") == priority), None)
            if not match:
                continue
            if priority in {"IN_PROGRESS", "UNSTARTED"}:
                action = {"task": "continue_branch" if priority == "IN_PROGRESS" else "start_branch",
                          "run": match["run"], "name": match["name"]}
                if "recommended_action" in match:
                    action["action"] = match["recommended_action"]
            else:
                action = {"task": "review_followup", "run": match["run"], "action": match["recommended_action"]}
            break
    return {"market": market, "target_shortlist": 1, "shortlisted_runs": shortlisted,
            "web_calls": sum(row["web_calls"] for row in entries), "branches": entries, "next": action}
