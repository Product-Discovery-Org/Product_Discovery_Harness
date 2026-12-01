#!/usr/bin/env python3
"""Repository CLI for the Product Discovery Harness."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from fcntl import flock, LOCK_EX
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from engine import CONFIG, FOCUS_CONFIG, ROOT, REPORT_FIELDS, Run, competition_queries
from evidence import identifier, require, usable
from market_tree import market_tree


def now():
    return datetime.now(timezone.utc)


def read(path):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    # Python's decoder permits NaN/Infinity and numbers outside float range.
    def finite(value):
        if isinstance(value, dict):
            return all(finite(item) for item in value.values())
        if isinstance(value, list):
            return all(finite(item) for item in value)
        return not isinstance(value, float) or math.isfinite(value)
    require(finite(data), "Non-finite JSON number")
    return data


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False, default=sorted) + "\n"


def execution_status(candidate):
    status = candidate["status"]
    if status in {"HOLD", "PARKED", "STOP"}:
        return status
    if status == "ACTIVE":
        return "READY"
    if status == "BUILD_READY":
        return "AWAITING_USER_DECISION"
    stage = candidate["stage"]
    gates = candidate["gates"]
    if stage == "PLAN" and gates["G3"] != "PASS":
        return "AWAITING_USER_DECISION" if candidate["hard_pass"] else "HOLD"
    if stage == "VALIDATE" and gates["G4"] != "PASS":
        return "AWAITING_USER_DECISION"
    if stage == "VALIDATE" and gates["G5"] == "PASS":
        return "WAITING_FOR_EVIDENCE"
    return "READY"


def report(run):
    require(run.finished, "Close the discovery run before publishing the shortlist")
    headings = ["서비스", "고객과 실제 문제", "국내 경쟁자와 대체재", "차별화 가설", "BM 가설",
                "1인 개발·운영 적합성", "고객 확보 경로", "치명적 위험과 미검증 항목", "최소 검증 방법"]
    candidates = run.shortlist()
    lines = ["# Product Discovery Harness 조사 결과", "", f"최종 후보 {len(candidates)}개",
             f"종료 사유 `{run.finished['reason']}`", ""]
    if not candidates:
        lines.append("이번 실행에서 모든 Shortlist Gate 조건을 충족한 후보가 없었습니다.")
    for c in candidates:
        lines.extend([f"## {c['name']}", ""])
        references = set()
        for title, key in zip(headings, REPORT_FIELDS):
            item = c["report"][key]
            ids = item["evidence_ids"]
            references.update(ids)
            linked = f" ({', '.join(ids)})" if ids else ""
            lines.append(f"- **{title}** {item['text']}{linked}")
        lines.append("")
        for key in sorted(references):
            row = c["ledger"][key]
            source = f"[{row['locator']}]({row['url']})" if row["url"] else row["locator"]
            lines.append(f"- {key} · E{row['level']} · {source}")
        lines.append("")
    if run.focus:
        lines.extend(["", "## 집중 탐색 기록", "", f"- 시장 {run.focus['market']}",
                      f"- 완료한 조사 세션 {len(run.focus_sessions) + 1}회",
                      f"- 웹 입력 누적 {run.web_calls}개 · 이번 세션 {run.session_web_calls}개"])
        phase_labels = {"landscape": "초기 탐색", "competition": "경쟁", "customer": "고객", "followup": "후속"}
        phase_totals = []
        for phase, label in phase_labels.items():
            count = run.web_by_phase[phase] + sum(session["web_by_phase"][phase] for session in run.focus_sessions)
            phase_totals.append(f"{label} {count}개")
        lines.append("- 단계별 웹 입력 누적 · " + " · ".join(phase_totals))
        for c in run.candidates.values():
            lines.extend(["", f"### {c['name']}", "",
                          f"- 판단 `{c['status']}` · G1 `{c['gates']['G1']}` · G2 `{c['gates']['G2']}`"])
            if c["reason"]:
                lines.append(f"- 종료 판단 {c['reason']}")
            competition = c.get("competition", {})
            for title, items in (
                ("미해결 경쟁 공백", c.get("critical_unknowns", [])),
                ("필수 미확인 채널", c.get("missing_critical_channels", [])),
                ("원문 접근 실패 채널", [key for key, item in competition.get("channels", {}).items()
                                    if item["outcome"] == "inaccessible"]),
                ("미조사 채널", c.get("unchecked_competition_channels", [])),
            ):
                if items:
                    lines.append(f"- {title} {', '.join(items)}")
            if c["assumptions"]:
                lines.extend(["", "#### 조사한 가설", ""])
                for key, item in c["assumptions"].items():
                    rows = [row for row in c["ledger"].values() if usable(row) and key in row["hypothesis_ids"]]
                    customer = [row["id"] for row in rows if row["level"] >= 2 and row["current_status"] == "current"]
                    linked = ", ".join(customer) if customer else "현재 고객 근거 없음"
                    lines.append(f"- **{key}** {item['claim']} ({linked})")
            if c["status"] == "HOLD":
                gaps = c.get("focus_gaps", {})
                used = {session["gap_id"] for session in run.focus_sessions}
                current_gaps = [gap for key, gap in gaps.items() if key not in used]
                lines.extend(["", "#### 다음 검증", ""])
                if not run.has_focus_session_slot():
                    lines.extend(["세션 한도에 도달했습니다. 추가 집중 조사는 새 실행에서 진행하세요.", ""])
                elif not current_gaps:
                    lines.append("새 후속 검증이 등록되면 같은 실행에서 이어갈 수 있습니다.")
                for gap in current_gaps:
                    lines.extend([f"- **{gap['id']}** {gap['question']}", f"  - 방법 {gap['method']}",
                                  f"  - 다음 검토 조건 {gap['advance_if']}",
                                  f"  - 보류 조건 {gap['hold_if']}"])
                    if gap["evidence_ids"]:
                        sources = []
                        for evidence_id in gap["evidence_ids"]:
                            row = c["ledger"][evidence_id]
                            if row["invalidated"]:
                                sources.append(f"{evidence_id} (무효)")
                            elif row["url"] and usable(row) and row["level"] <= 2 and not row["experiment_id"]:
                                sources.append(f"[{evidence_id}]({row['url']})")
                            else:
                                sources.append(evidence_id)
                        lines.append(f"  - 관련 근거 {', '.join(sources)}")
                    if gap.get("test_id"):
                        test = c["tests"][gap["test_id"]]
                        lines.append(f"  - 검증 카드 `{gap['test_id']}` · 판정 "
                                     f"`{test.get('result', {}).get('outcome', 'WAITING_FOR_EVIDENCE')}`")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=ROOT / "state")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("run")
    init.add_argument("--mode", choices=["auto", "manual", "focus"], default="auto")
    init.add_argument("--budget", type=Path)
    init.add_argument("--market", help="Required for focus mode")
    resume = sub.add_parser("resume-focus")
    resume.add_argument("run")
    resume.add_argument("--gap", required=True)
    resume.add_argument("--reason", required=True)
    apply = sub.add_parser("apply")
    apply.add_argument("run")
    apply.add_argument("event", type=Path)
    approve = sub.add_parser("approve")
    approve.add_argument("run")
    approve.add_argument("candidate")
    approve.add_argument("action")
    approve.add_argument("--scope", required=True)
    approve.add_argument("--user-message-ref", required=True)
    for name in ("next", "check", "view"):
        cmd = sub.add_parser(name)
        cmd.add_argument("run")
        if name == "view":
            cmd.add_argument("--candidate")
    out = sub.add_parser("report")
    out.add_argument("run")
    out.add_argument("--output", type=Path)
    queries = sub.add_parser("queries")
    queries.add_argument("market")
    tree = sub.add_parser("tree", help="Compare separate focus runs in a single market")
    tree.add_argument("manifest", type=Path)
    args = parser.parse_args()

    if args.command == "queries":
        print(as_json(competition_queries(args.market)), end="")
        return
    if args.command == "tree":
        print(as_json(market_tree(read(args.manifest), args.state_dir, read)), end="")
        return
    require(identifier(args.run), "Invalid run ID")
    state_dir = args.state_dir
    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / f"{args.run}.json"
    with open(state_dir / f".{args.run}.lock", "a", encoding="utf-8") as lock:
        flock(lock, LOCK_EX)
        if args.command == "init":
            require(not path.exists(), "Run already exists")
            budget = read(args.budget) if args.budget else dict(CONFIG)
            data = {"schema": "1.1", "id": args.run, "mode": args.mode, "budget": budget,
                    "created_at": now().isoformat(), "events": []}
            if args.mode == "focus":
                data["schema"] = "1.2"
                data["focus"] = {**FOCUS_CONFIG, "market": args.market}
                budget.update(max_rounds=1, max_candidates=1, min_candidates_per_round=1,
                              max_candidates_per_round=1, max_shortlist=1,
                              max_web_calls=sum(FOCUS_CONFIG["web_by_phase"].values()))
            else:
                require(args.market is None, "--market is for focus mode")
            Run(deepcopy(data))
            write(path, as_json(data))
            print(path)
            return
        data = read(path)
        require(data["id"] == args.run, "Run ID does not match journal filename")
        if args.command in {"apply", "approve", "resume-focus"}:
            if args.command == "apply":
                event = read(args.event)
                require(event.get("type") not in {"approve", "resume_focus"},
                        "Use the explicit approve or resume-focus command")
            elif args.command == "resume-focus":
                event = {"type": "resume_focus", "gap_id": args.gap, "reason": args.reason}
            else:
                event = {"type": "approve", "candidate": args.candidate, "action": args.action, "actor": "user",
                         "scope": args.scope, "user_message_ref": args.user_message_ref}
            require("at" not in event, "The engine supplies the event timestamp")
            event["at"] = now().isoformat()
            data["events"].append(event)
            run = Run(deepcopy(data))
            write(path, as_json(data))
            print(as_json(run.next(now())), end="")
            return
        run = Run(data)
        if args.command == "next":
            print(as_json(run.next(now())), end="")
        elif args.command == "view":
            selected = run.candidates[args.candidate] if args.candidate else None
            payload = {**selected, "execution_status": execution_status(selected)} if selected else {
                "id": data["id"], "mode": run.mode, "budget": run.budget, "web_calls": run.web_calls,
                "rounds": run.rounds, "event_count": run.event_count, "finished": run.finished,
                "candidates": [{**{field: c[field] for field in ("id", "name", "stage", "status", "gates",
                                                                 "reviews", "fingerprint", "reason")},
                                "execution_status": execution_status(c)} for c in run.candidates.values()],
                "decision_log": run.decision_log, "failure_log": run.failure_log,
            }
            if run.focus and not selected:
                payload.update(focus=run.focus, focus_sessions=run.focus_sessions,
                               session_web_calls=run.session_web_calls, web_by_phase=run.web_by_phase)
            print(as_json(payload), end="")
        elif args.command == "report":
            content = report(run)
            if args.output:
                write(args.output, content)
                print(args.output)
            else:
                print(content, end="")
        else:
            print(as_json({"valid": True, "events": len(data["events"]), "next": run.next(now())}), end="")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as error:
        raise SystemExit(f"PDH: {error}") from None
