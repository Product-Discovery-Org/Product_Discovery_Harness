"""Prepare independent synthetic reviews and collect their responses outside discovery state."""

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import uuid
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
CHOICES = ("try", "keep_current", "defer", "unknown")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def string(value):
    return isinstance(value, str) and bool(value.strip())


def read_object(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"{path}: JSON 객체가 필요합니다")
    return value


def study_key(study):
    canonical = json.dumps(study, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def check_study(study):
    mode = study.get("mode")
    require(mode in ("concept", "service"), "mode: concept 또는 service")
    require(string(study.get("brief")), "brief: 기획 설명이 필요합니다")
    if mode == "service":
        url = urlsplit(study.get("url") if string(study.get("url")) else "")
        require(url.scheme in ("http", "https") and url.hostname and not url.username
                and not url.password, "url: 서비스의 HTTP(S) 주소가 필요합니다")
        require(string(study.get("task")), "task: 사용자 목표가 필요합니다")
    sources = study.get("sources", {})
    require(isinstance(sources, dict), "sources: 출처 ID별 객체가 필요합니다")
    for key, item in sources.items():
        require(string(key) and isinstance(item, dict) and string(item.get("locator"))
                and string(item.get("observation")), f"출처 {key}: locator, observation 필요")
    profiles = study.get("personas")
    require(isinstance(profiles, list) and 1 <= len(profiles) <= 10, "페르소나는 1~10개입니다")
    for profile in profiles:
        require(isinstance(profile, dict) and string(profile.get("situation")), "situation 필요")
        refs = profile.get("source_ids")
        require(isinstance(refs, list) and all(string(s) and s in sources for s in refs),
                "source_ids: 등록된 출처 ID 배열이 필요합니다")
        assumptions = profile.get("assumptions")
        require(isinstance(assumptions, list) and all(string(a) for a in assumptions),
                "assumptions: 가정 배열이 필요합니다")
        require(refs or assumptions, "출처가 없는 프로필에는 가정을 명시하세요")


def profiles(study):
    return {f"P{i:02}": profile for i, profile in enumerate(study["personas"], 1)}


def packet(study, participant):
    group = profiles(study)
    require(participant in group, "알 수 없는 페르소나 ID")
    profile = group[participant]
    result = {
        "study_key": study_key(study), "participant": participant, "mode": study["mode"],
        "situation": profile["situation"], "assumptions": profile["assumptions"],
        "source_observations": {key: study["sources"][key]["observation"]
                                for key in profile["source_ids"]},
    }
    if study["mode"] == "concept":
        result["brief"] = study["brief"]
    else:
        result.update(url=study["url"], task=study["task"])
    return result


def validate_response(study, response):
    participant = response.get("participant")
    require(isinstance(participant, str) and participant in profiles(study),
            "알 수 없는 페르소나 ID")
    require(response.get("study_key") == study_key(study), "검토한 기획 버전이 다릅니다")
    require(response.get("choice") in CHOICES, "choice: " + ", ".join(CHOICES))
    for field in ("understanding", "reason", "uncertainty", "customer_question"):
        require(string(response.get(field)), f"{field}: 응답이 필요합니다")
    fields = {"study_key", "participant", "choice", "understanding", "reason",
              "uncertainty", "customer_question"}
    if study["mode"] == "service":
        fields.update(("outcome", "actions"))
        require(response.get("outcome") in ("completed", "stopped", "blocked"),
                "outcome: completed, stopped 또는 blocked")
        actions = response.get("actions")
        require(isinstance(actions, list) and actions,
                "브라우저 관찰이 없으면 응답을 제출하지 말고 미검토로 두세요")
        for action in actions:
            require(isinstance(action, dict) and set(action) == {"action", "observed", "locator"}
                    and all(string(v) for v in action.values()), "action, observed, locator 필요")
    require(set(response) == fields, "응답에 해당 모드가 지원하지 않는 필드가 있습니다")


def open_state(state_dir):
    state_dir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(state_dir / "responses.sqlite3")
    db.execute("CREATE TABLE IF NOT EXISTS responses (study TEXT, participant TEXT, "
               "body TEXT NOT NULL, PRIMARY KEY (study, participant))")
    db.execute("CREATE TABLE IF NOT EXISTS service_runs (study TEXT, participant TEXT, "
               "run_id TEXT NOT NULL, PRIMARY KEY (study, participant))")
    return db


def start_service(db, study, participant, target):
    require(study["mode"] == "service", "service 모드에서만 실행할 수 있습니다")
    item = packet(study, participant)
    require(target == item["url"], "사용자가 지정한 테스트 URL과 study.url이 다릅니다")
    key = (item["study_key"], participant)
    run_id = "pdh-" + uuid.uuid4().hex
    with db:
        db.execute("BEGIN IMMEDIATE")
        require(not db.execute("SELECT 1 FROM responses WHERE study=? AND participant=?", key).fetchone(),
                "이미 응답이 기록되었습니다")
        require(db.execute("INSERT OR IGNORE INTO service_runs VALUES (?, ?, ?)",
                           (*key, run_id)).rowcount, "이미 실행 중입니다. report에서 run_id를 확인하세요")
    return {"run_id": run_id, "packet": item}


def release(db, key, participant, run_id):
    with db:
        deleted = db.execute("DELETE FROM service_runs WHERE study=? AND participant=? AND run_id=?",
                             (key, participant, run_id))
        require(deleted.rowcount, "일치하는 진행 중 실행이 없습니다")


def collect(db, study, response, run_id):
    key = study_key(study)
    with db:
        db.execute("BEGIN IMMEDIATE" if response is not None else "BEGIN")
        rows = db.execute("SELECT participant, body FROM responses WHERE study=? ORDER BY participant",
                          (key,)).fetchall()
        answers = {pid: json.loads(body) for pid, body in rows}
        active = dict(db.execute("SELECT participant, run_id FROM service_runs WHERE study=?", (key,)))
        if response is not None:
            pid = response["participant"]
            if pid in answers:
                require(answers[pid] == response, "이미 다른 응답이 기록되었습니다")
            else:
                if study["mode"] == "service":
                    require(pid in active and active[pid] == run_id, "진행 중 실행의 --run-id가 필요합니다")
                    db.execute("DELETE FROM service_runs WHERE study=? AND participant=?", (key, pid))
                    del active[pid]
                db.execute("INSERT INTO responses VALUES (?, ?, ?)",
                           (key, pid, json.dumps(response, ensure_ascii=False, sort_keys=True)))
                answers[pid] = response
    return {"study_key": key, "level": "E0", "synthetic": True, "received": sorted(answers),
            "active": active, "pending": [p for p in profiles(study) if p not in answers and p not in active],
            **({"study": study, "responses": answers} if response is None else {})}


def export_bundle(study, participant, parent, run_id=None):
    require(study["mode"] == "service", "humanish는 service 모드에서 사용합니다")
    item = packet(study, participant)
    # Both definitions refer to this exact revision, even if copied out of the bundle.
    actor_id = f"{participant.lower()}-{item['study_key']}"
    persona = {"schema": "humanish.persona.v1", "id": actor_id, "name": participant,
               "summary": item["situation"],
               "background": json.dumps({"observations": item["source_observations"],
                                         "assumptions": item["assumptions"]}, ensure_ascii=False),
               "constraints": ["Use disposable data. Stay within the requested task."]}
    spec = {"schema": "humanish.study.v3", "id": actor_id, "title": f"PDH {participant}",
            "route": "computer-use", "mode": "live" if run_id else "dry-run",
            "subject": {"source": "app-url", "appUrl": study["url"]},
            "actor": {"type": "openai-computer-use", "persona": actor_id, "mission": study["task"]},
            "execution": {"target": "e2b-desktop", "timeoutMs": 120000},
            "policies": {"allowPublicTargets": True}, "defaults": {"open": False}}
    parent.mkdir(parents=True, exist_ok=True)
    dest = parent / (run_id or f"preview-{actor_id}")
    files = {f"humanish/personas/{actor_id}.yaml": persona, f"humanish/studies/{actor_id}.yaml": spec}
    with tempfile.TemporaryDirectory(dir=parent) as staging:
        bundle = Path(staging) / "bundle"
        for name, body in files.items():
            path = bundle / name
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            bundle.rename(dest)
        except OSError:
            # A preview may already exist. Never merge or overwrite another definition.
            if not dest.is_dir() or any(read_object(dest / name) != body for name, body in files.items()):
                raise
    return {"directory": str(dest.resolve()), "id": actor_id, "mode": spec["mode"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=ROOT / "state" / "persona-reviews")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("packet", "record", "report", "humanish", "claim", "release"):
        cmd = commands.add_parser(name)
        cmd.add_argument("study", type=Path)
        if name in ("packet", "humanish", "claim", "release"):
            cmd.add_argument("participant")
        if name == "humanish":
            cmd.add_argument("directory", type=Path)
        if name == "claim":
            cmd.add_argument("--target", required=True)
            cmd.add_argument("--humanish-dir", type=Path)
        if name == "release":
            cmd.add_argument("--run-id", required=True)
        if name == "record":
            cmd.add_argument("response", type=Path)
            cmd.add_argument("--run-id")
    args = parser.parse_args()
    try:
        study = read_object(args.study)
        check_study(study)
        if args.command == "packet":
            output = packet(study, args.participant)
        elif args.command == "humanish":
            output = export_bundle(study, args.participant, args.directory)
        else:
            db = open_state(args.state_dir)
            try:
                if args.command == "claim":
                    output = start_service(db, study, args.participant, args.target)
                    if args.humanish_dir:
                        output["bundle"] = export_bundle(study, args.participant, args.humanish_dir,
                                                         output["run_id"])
                elif args.command == "release":
                    release(db, study_key(study), args.participant, args.run_id)
                    output = {"released": args.participant}
                else:
                    response = read_object(args.response) if args.command == "record" else None
                    if response is not None:
                        validate_response(study, response)
                    output = collect(db, study, response, getattr(args, "run_id", None))
            finally:
                db.close()
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(2, f"오류: {exc}\n")
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
