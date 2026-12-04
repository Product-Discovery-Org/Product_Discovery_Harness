#!/usr/bin/env python3
"""Local development task journal for multiple Git repositories."""
import argparse
from fcntl import flock, LOCK_EX
from pathlib import Path
import subprocess

from engine import ROOT, Run
from evidence import identifier, require
from pdh import as_json, now, read, write


def git(repo, *args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(repo), *args],
        capture_output=True, text=True,
    )
    require(result.returncode == 0, result.stderr.strip() or f"Git command failed in {repo}")
    return result.stdout.rstrip("\n")


def repo_root(path):
    return Path(git(path, "rev-parse", "--show-toplevel")).resolve()


def workspace(repo):
    require(repo_root(repo) == repo, f"Recorded path is no longer a Git worktree root: {repo}")
    status = git(repo, "status", "--porcelain=v2", "--branch", "--untracked-files=normal")
    lines = status.split("\n")
    headers = dict(line[2:].split(" ", 1) for line in lines if line.startswith("# "))
    return {
        "branch": None if headers["branch.head"] == "(detached)" else headers["branch.head"],
        "commit": None if headers["branch.oid"] == "(initial)" else headers["branch.oid"],
        "dirty": any(not line.startswith("# ") for line in lines),
    }


def inspect_workspace(repo):
    try:
        return {"workspace": workspace(Path(repo))}
    except (ValueError, OSError) as error:
        return {"workspace": None, "workspace_error": str(error)}


def discovery_source(state_dir, run_id, candidate_id):
    require(identifier(run_id) and identifier(candidate_id), "Invalid discovery run or candidate ID")
    journal = read(state_dir / f"{run_id}.json")
    require(journal["id"] == run_id, "Run ID does not match journal filename")
    run = Run(journal)
    candidate = run.candidates.get(candidate_id)
    require(candidate is not None, f"Discovery candidate not found: {candidate_id}")
    require(candidate["status"] == "BUILD_READY", "Discovery candidate must be BUILD_READY")
    brief = candidate["brief"]
    require(run.has_approval(candidate, "development", brief["digest"]),
            "Development approval is required for this brief version")
    return {"run": run_id, "candidate": candidate_id, "brief_locator": brief["body"]["locator"],
            "brief_digest": brief["digest"]}


def read_task(path):
    task = read(path)
    require(task["id"] == path.stem, "Task ID does not match journal filename")
    return task


def task_summary(task):
    latest = task["checkpoints"][-1] if task["checkpoints"] else {}
    return {
        **{key: task[key] for key in ("id", "repo", "goal")},
        "status": latest.get("status", "in_progress"),
        "next_action": latest.get("next_action"),
        "updated_at": latest.get("at", task["created_at"]),
    }


def task_matches(task, query):
    fields = [task["id"], task["repo"], task["goal"], *task["acceptance"]]
    fields.extend(checkpoint["note"] for checkpoint in task["checkpoints"])
    return any(query in field.casefold() for field in fields)


def nonempty(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("Provide non-empty text")
    return value.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=ROOT / "state")
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="Record a development task and its starting Git state")
    start.add_argument("task")
    start.add_argument("--repo", type=Path, required=True)
    start.add_argument("--goal", type=nonempty, required=True)
    start.add_argument("--acceptance", type=nonempty, action="append", required=True)
    start.add_argument("--from-discovery", nargs=2, metavar=("RUN", "CANDIDATE"))
    list_tasks = sub.add_parser("list", help="List tasks across repositories")
    list_tasks.add_argument("--query", type=nonempty,
                            help="Find text in task IDs, repository paths, goals, acceptance criteria or notes")
    view = sub.add_parser("view", help="Read task history and current Git state")
    view.add_argument("task")
    checkpoint = sub.add_parser("checkpoint", help="Record progress, verification and the next action")
    checkpoint.add_argument("task")
    checkpoint.add_argument("--note", type=nonempty, required=True)
    checkpoint.add_argument("--verification", type=nonempty, action="append", default=[])
    checkpoint.add_argument("--next", dest="next_action", type=nonempty)
    checkpoint.add_argument("--status", choices=("in_progress", "blocked", "complete"), default="in_progress")
    args = parser.parse_args()
    directory = args.state_dir / "development"

    if args.command == "list":
        query = args.query.casefold() if args.query else None
        tasks = []
        for path in directory.glob("*.json"):
            task = read_task(path)
            if query is None or task_matches(task, query):
                tasks.append(task_summary(task))
        print(as_json(sorted(tasks, key=lambda task: task["updated_at"], reverse=True)), end="")
        return

    require(identifier(args.task), "Invalid task ID")
    path = directory / f"{args.task}.json"
    if args.command == "start":
        require(not path.exists(), f"Task already exists: {args.task}")
        repo = repo_root(args.repo.expanduser().resolve())
        source = discovery_source(args.state_dir, *args.from_discovery) if args.from_discovery else None
        task = {
            "id": args.task, "repo": str(repo), "goal": args.goal, "acceptance": args.acceptance,
            "created_at": now().isoformat(), "baseline": workspace(repo),
            "discovery": source, "checkpoints": [],
        }
        write(path, as_json(task), overwrite=False)
        print(as_json(task_summary(task)), end="")
    elif args.command == "view":
        task = read_task(path)
        print(as_json({**task, **task_summary(task), **inspect_workspace(task["repo"])}), end="")
    else:
        require(path.is_file(), f"Task not found: {args.task}")
        if args.status == "complete":
            require(args.verification, "Record verification before marking a task complete")
        else:
            require(args.next_action, "Record the next action for an open task")
        with open(directory / f".{args.task}.lock", "a", encoding="utf-8") as lock:
            flock(lock, LOCK_EX)
            task = read_task(path)
            current = inspect_workspace(task["repo"])
            if args.status == "complete":
                require(current["workspace"] is not None, current.get("workspace_error"))
            task["checkpoints"].append({
                "at": now().isoformat(), "status": args.status, "note": args.note,
                "verification": args.verification, "next_action": args.next_action, **current,
            })
            write(path, as_json(task))
            print(as_json(task_summary(task)), end="")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError) as error:
        raise SystemExit(f"Development: {error}") from None
