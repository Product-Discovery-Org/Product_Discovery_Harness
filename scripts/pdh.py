#!/usr/bin/env python3
"""Repository CLI for the Product Discovery Harness."""
import argparse
from datetime import datetime, timezone
from fcntl import flock, LOCK_EX
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from engine import (CONFIG, FOCUS_CONFIG, LEGACY_SCHEMAS, ROOT, REPORT_FIELDS,
                    RESEARCH_EVENTS, RESEARCH_EVENT_SCHEMA, ReplayError, Run, competition_queries)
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


def write(path, content, *, overwrite=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        if overwrite:
            temp.replace(path)
        else:
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def inside_state(path, state_dir):
    # resolve() follows symlinks, but preserves case aliases on case-insensitive volumes.
    return any(parent.exists() and parent.samefile(state_dir) for parent in (path, *path.parents))


def check_output(path, state_dir, command):
    protected = {".json", ".lock"}
    entry = path.parent.resolve() / path.name
    target = path.resolve()
    for location in {entry, target}:
        if inside_state(location, state_dir):
            require(command == "report" and location.suffix.casefold() not in protected,
                    "Choose an output path outside the state journals and locks")
    if target.is_file() and target.stat().st_nlink > 1:
        require(not any(record.suffix.casefold() in protected and record.is_file() and record.samefile(target)
                        for record in state_dir.rglob("*")), "Output aliases a state journal or lock")


def recover(data, state_dir, output_dir, through):
    try:
        Run(data)
    except ReplayError as error:
        first_invalid = error.number
        reason = str(error)
    else:
        raise ValueError("Journal replays successfully; no recovery needed")

    if output_dir is None:
        require(through is None, "--through requires --output-dir")
        return {"first_invalid_event": first_invalid, "reason": reason, "events": data["events"]}

    require(through is not None and 0 <= through < first_invalid,
            f"Choose --through between 0 and {first_invalid - 1} (inclusive)")
    require(not inside_state(output_dir.resolve(), state_dir), "Recover outside the current state directory")
    events = []
    withheld = []
    for number, event in enumerate(data["events"][:through], start=1):
        if event["type"] == "build_ready" or (event["type"] == "approve" and
                event["action"] in {"development", "deployment"}):
            withheld.append(number)
        else:
            events.append(event)
    recovered = {**data, "events": events}
    Run(recovered)
    output = output_dir / f"{data['id']}.json"
    write(output, as_json(recovered), overwrite=False)
    return {"output": str(output), "through": through, "withheld_events": withheld,
            "remaining_events": len(data["events"]) - through}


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


def test_status(action):
    task = action["task"]
    if task == "review_result":
        return f"결과 기록 완료 `{action['outcome']}`"
    return {
        "await_result": "시작 기록 완료 · 관찰 수집 단계",
        "request_approval": "승인 대기",
        "start_test": "승인 기록 확인 · `start_test` 이벤트 필요",
    }[task]


def public_evidence(candidate, ids, publish):
    ledger = candidate["ledger"]
    lines = []
    for key in ids:
        row = ledger[key]
        if not usable(row):
            continue
        if (candidate["id"], key) in publish and row["url"] and row["level"] <= 2 and not row["experiment_id"] and row["kind"] in {
            "official", "market_signal", "public_experience", "observed_workaround",
        }:
            date = row["observed_at"] or row.get("observed_month")
            when = f" · {date}" if date else ""
            lines.append(f"  - [{key}]({row['url']}){when} · {row['locator']} · {row['observation']}")
            if row["limitations"]:
                lines.append(f"    - 한계 {row['limitations']}")
        else:
            lines.append(f"  - 관련 근거 {key}")
    counters = dict.fromkeys(counter for key in ids if usable(ledger[key])
                             for counter in ledger[key]["counter_evidence_ids"] if usable(ledger[counter]))
    if counters:
        lines.append("  - 반례 근거 " + ", ".join(counters))
    return lines


def report(run, publish_evidence=()):
    require(run.finished, "Close the discovery run before publishing the shortlist")
    headings = ["서비스", "고객과 실제 문제", "국내 경쟁자와 대체재", "차별화 가설", "BM 가설",
                "1인 개발·운영 적합성", "고객 확보 경로", "치명적 위험과 미검증 항목", "최소 검증 방법"]
    publish = set()
    for ref in publish_evidence:
        cid, _, key = ref.partition("/")
        require(cid in run.candidates and key in run.candidates[cid]["ledger"], "Expected candidate/evidence ID")
        publish.add((cid, key))
    shown = {cid: set() for cid in run.candidates}

    def append_evidence(candidate, ids):
        seen = shown[candidate["id"]]
        lines.extend(public_evidence(candidate, [key for key in ids if key not in seen], publish))
        seen.update(ids)

    candidates = run.shortlist()
    lines = ["# Product Discovery Harness 조사 결과", "", f"최종 후보 {len(candidates)}개",
             f"종료 사유 `{run.finished['reason']}`", ""]
    progress = run.research_progress()
    if first := progress["first_decision"]:
        lines.append(f"- 첫 판단 기록 `{first['event']}` · 웹 입력 {first['web_inputs']}개")
    lines.append(f"- 검증 카드 {progress['tests_locked']}개 · 시작 {progress['tests_started']}개 · "
                 f"결과 {progress['tests_with_result']}개 · 중단 후보 {progress['candidates_stopped']}개")
    lines.append("")
    if not candidates:
        lines.append("이번 실행에서 모든 Shortlist Gate 조건을 충족한 후보가 없었습니다.")
    recommended = run.next(run.now).get("recommended_action")
    if recommended:
        task = recommended["task"]
        candidate = run.candidates[recommended["candidate"]]
        lines.extend(["", "## 추천 행동", ""])
        if "test_id" in recommended:
            lines.append(f"- **{candidate['name']}** · 카드 `{recommended['test_id']}` · {test_status(recommended)}")
            if task == "request_approval":
                if candidate["tests"][recommended["test_id"]]["card"]["contact_required"]:
                    lines.append("  - 실제 접근 가능한 모집 경로를 확인합니다.")
                approvals = ", ".join(f"`{action}`" for action in recommended["missing_approvals"])
                lines.append(f"  - 필요한 승인 {approvals}")
        elif task == "prepare_focus":
            lines.append(f"- **{candidate['name']}**의 확인 질문을 새 집중 탐색에서 검토합니다.")
        elif task == "resume_focus":
            lines.append(f"- **{candidate['name']}** · 후속 질문 `{recommended['id']}`로 집중 탐색 재개")
    leads = run.validation_leads()
    lead_questions = {lead["candidate"]: lead["question"] for lead in leads}
    if leads:
        lines.extend(["", "## 우선 검증 후보", ""])
        for lead in leads:
            lines.extend([f"- **{lead['name']}** · {lead['segment']}",
                          f"  - 확인 질문 {lead['question']}",
                          f"  - 다음 검토 조건 {lead['advance_if']}", f"  - 중단 조건 {lead['stop_if']}"])
            append_evidence(run.candidates[lead["candidate"]], lead["evidence_ids"])
    if run.candidates:
        labels = {"REFINE": "구체화", "CHECK_ONCE": "한 번 더 확인", "AWAIT_RESULT": "결과 대기",
                  "PARK": "보류하고 다음 후보로", "DROP": "드랍"}
        lines.extend(["", "## 조사 판단", ""])
        for c in run.candidates.values():
            triage = run.research_triage(c)
            if triage is None:
                continue
            lines.append(f"- **{c['name']} · {labels[triage['outcome']]}** · {triage['reason']}")
            for key, label in (("question", "확인 질문"), ("reopen_if", "다시 볼 조건")):
                if key in triage and (key != "question" or triage[key] != lead_questions.get(c["id"])):
                    lines.append(f"  - {label} {triage[key]}")
            append_evidence(c, triage.get("evidence_ids", []))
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
        append_evidence(c, sorted(references))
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
                triage = run.research_triage(c)
                if triage.get("gap_id"):
                    current_gaps = [gaps[triage["gap_id"]]]
                heading = "재개 시 확인할 기준" if triage["outcome"] == "PARK" else "다음 검증"
                lines.extend(["", f"#### {heading}", ""])
                if not run.has_focus_session_slot():
                    lines.extend(["세션 한도에 도달했습니다. 추가 집중 조사는 새 실행에서 진행하세요.", ""])
                elif not current_gaps:
                    lines.append("새 후속 검증이 등록되면 같은 실행에서 이어갈 수 있습니다.")
                for gap in current_gaps:
                    shown_questions = (lead_questions.get(c["id"]), triage.get("question"))
                    question = "" if gap["question"] in shown_questions else f" {gap['question']}"
                    lines.extend([f"- **{gap['id']}**{question}", f"  - 방법 {gap['method']}",
                                  f"  - 다음 검토 조건 {gap['advance_if']}",
                                  f"  - 보류 조건 {gap['hold_if']}"])
                    if "stop_if" in gap:
                        lines.append(f"  - 중단 조건 {gap['stop_if']}")
                    append_evidence(c, gap["evidence_ids"])
                    if gap.get("test_id"):
                        test_id = gap["test_id"]
                        if not recommended or test_id != recommended.get("test_id"):
                            lines.append(f"  - 검증 카드 `{test_id}` · {test_status(run.test_action(c, test_id))}")
    return "\n".join(lines) + "\n"


def interview_handoff(run, candidate_id, test_id):
    candidate = run.candidates.get(candidate_id)
    require(candidate is not None, "Unknown candidate")
    test = candidate["tests"].get(test_id)
    require(test and test["scope"] == "evidence_only" and test["card"]["metric_kind"] == "problem_behavior",
            "Lock an evidence_only problem_behavior test before preparing its interview handoff")
    card = test["card"]
    require(card["contact_required"], "Interview handoff requires a card with contact_required=true")
    priority = candidate.get("research_priority", {})
    if "started_at" not in test and run.research_paused(candidate):
        reason = candidate["reason"] if candidate["status"] in {"PARKED", "STOP"} else priority["reason"]
        lines = [f"# {candidate['name']} 고객 인터뷰 보류", "", f"- 검증 카드 `{test_id}`",
                 f"- 중단 또는 보류 사유 · {reason}"]
        if priority.get("reopen_if") and candidate["status"] != "STOP":
            lines.append(f"- 다시 검토할 조건 · {priority['reopen_if']}")
        return "\n".join(lines) + "\n"
    action = run.test_action(candidate, test_id)
    missing = action.get("missing_approvals", [])
    status = test_status(action)
    lines = [f"# {candidate['name']} 고객 인터뷰 준비", "", f"- 검증 카드 `{test_id}` · {status}"]
    if missing:
        lines.append("- 필요한 승인 " + ", ".join(f"`{action}`" for action in missing))
    lines.append(f"- 잠긴 기준 digest `{test['digest']}`")
    if action["task"] in {"request_approval", "start_test"}:
        lines.append("- 모집 문안은 초안입니다. 해당 승인을 기록하고 `start_test`를 적용한 뒤 모집과 관찰을 진행합니다.")
    lines.extend(["", "## 연구 질문과 모집 조건", ""])
    for key in card["hypothesis_ids"]:
        lines.append(f"- **{key}** {candidate['assumptions'][key]['claim']}")
    for label, key in (("대상", "segment"), ("모집 경로", "recruitment"), ("분모", "denominator"),
                       ("제외 기준", "exclusions"), ("최소 유효 표본", "n_min"), ("기간", "duration"),
                       ("담당", "owner"), ("실험 비용(원)", "cost_krw"), ("관찰 방법", "method")):
        lines.append(f"- {label} · {card[key]}")
    lines.extend(["", "## 모집 문안 초안", "",
                  "> 안녕하세요. [대상 과업]을 최근에 직접 해보신 분의 경험을 듣고 있습니다. 당시 어떤 순서로 진행했고 어떤 도구를 사용했는지 [소요 시간] 정도 이야기 나누고 싶습니다. 관심이 있으시면 가능한 시간을 알려주세요.",
                  "", "## 인터뷰 질문", "",
                  "1. [대상 과업]을 가장 최근에 직접 했던 때를 떠올려 주세요. 언제였고 어떻게 시작했나요?",
                  "2. 처음부터 끝까지 어떤 순서로 진행했나요? 계획과 달라진 일이 있었다면 그때 무엇을 했나요?",
                  "3. 어떤 도구나 방법을 실제로 썼나요? 공유할 수 있는 기록이 있다면 민감한 부분을 가리고 보여주실 수 있나요?",
                  "4. 각각에 시간이나 비용을 얼마나 썼나요? 최종적으로 어떻게 끝났나요?",
                  "5. 같은 일을 수월하게 마쳤던 최근 사례가 있다면 무엇이 달랐나요?",
                  "", "## 관찰 기록과 사전 판정 기준", "",
                  "- 익명 참여자 ID, 관찰일, 사건일, 대상 조건, 실제 행동·대안·결과, 시간·비용, 반례와 로컬 원자료 위치를 기록합니다. 같은 참여자의 사건은 같은 독립 그룹으로 연결합니다.",
                  "- 관찰 결과를 기록할 때 `experiment_id`에 카드 ID를 연결합니다. 의견과 과거에 한 행동을 구분합니다.",
                  f"- 측정값 · {card['metric']}",
                  f"- 성공 · {card['success_min']} 이상 · {card['success_rule']}",
                  f"- 실패 · {card['failure_max']} 이하 · {card['failure_rule']}",
                  f"- 유효성 조건 · {card['validity']}",
                  f"- 중단 조건 · {card['stop']}"])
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
    out.add_argument("--publish-evidence", action="append", default=[], metavar="CANDIDATE/ID",
                     help="Include a reviewed public ledger row in this report (repeatable)")
    out.add_argument("run")
    out.add_argument("--output", type=Path)
    handoff = sub.add_parser("handoff", help="Prepare an interview from a locked evidence-only card")
    handoff.add_argument("run")
    handoff.add_argument("--candidate", required=True)
    handoff.add_argument("--test", required=True)
    handoff.add_argument("--output", type=Path)
    legacy = sub.add_parser("export-legacy", help="Copy a run for a PDH version before schema 1.3")
    legacy.add_argument("run")
    legacy.add_argument("--output-dir", type=Path, required=True)
    recovery = sub.add_parser("recover", help="Inspect failed replay or copy a verified prefix without build authority")
    recovery.add_argument("run")
    recovery.add_argument("--through", type=int, help="Last original event to include (1-based, 0 for none)")
    recovery.add_argument("--output-dir", type=Path)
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
            data = {"schema": LEGACY_SCHEMAS[args.mode], "id": args.run, "mode": args.mode, "budget": budget,
                    "created_at": now().isoformat(), "events": []}
            if args.mode == "focus":
                data["focus"] = {**FOCUS_CONFIG, "market": args.market}
                budget.update(max_rounds=1, max_candidates=1, min_candidates_per_round=1,
                              max_candidates_per_round=1, max_shortlist=1,
                              max_web_calls=sum(FOCUS_CONFIG["web_by_phase"].values()))
            else:
                require(args.market is None, "--market is for focus mode")
            Run(data)
            write(path, as_json(data))
            print(path)
            return
        data = read(path)
        require(data["id"] == args.run, "Run ID does not match journal filename")
        if args.command == "recover":
            print(as_json(recover(data, state_dir, args.output_dir, args.through)), end="")
            return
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
            run = Run(data)
            if data["schema"] != RESEARCH_EVENT_SCHEMA and any(
                    item["type"] in RESEARCH_EVENTS for item in data["events"]):
                data["schema"] = RESEARCH_EVENT_SCHEMA
            write(path, as_json(data))
            print(as_json(run.next(now())), end="")
            return
        run = Run(data)
        if args.command == "export-legacy":
            require(not args.output_dir.resolve().is_relative_to(state_dir.resolve()),
                    "Export legacy journals outside the current state directory")
            events = [event for event in data["events"] if event["type"] not in RESEARCH_EVENTS]
            legacy_data = {**data, "schema": LEGACY_SCHEMAS[run.mode], "events": events}
            try:
                Run(legacy_data)
            except ValueError as error:
                raise ValueError(f"Legacy replay would fail; continue with the current journal: {error}") from error
            output = args.output_dir / path.name
            write(output, as_json(legacy_data), overwrite=False)
            print(output)
        elif args.command == "next":
            print(as_json(run.next(now())), end="")
        elif args.command == "view":
            selected = run.candidates[args.candidate] if args.candidate else None
            payload = {**selected, "execution_status": execution_status(selected),
                       "triage": run.research_triage(selected)} if selected else {
                "id": data["id"], "mode": run.mode, "budget": run.budget, "web_calls": run.web_calls,
                "rounds": run.rounds, "event_count": run.event_count, "finished": run.finished,
                "candidates": [{**{field: c[field] for field in ("id", "name", "stage", "status", "gates",
                                                                 "reviews", "fingerprint", "reason")},
                                "execution_status": execution_status(c), "triage": run.research_triage(c)}
                               for c in run.candidates.values()],
                "decision_log": run.decision_log, "failure_log": run.failure_log,
                "validation_leads": run.validation_leads(), "research_progress": run.research_progress(),
            }
            if run.focus and not selected:
                payload.update(focus=run.focus, focus_sessions=run.focus_sessions,
                               session_web_calls=run.session_web_calls, web_by_phase=run.web_by_phase)
            print(as_json(payload), end="")
        elif args.command in {"report", "handoff"}:
            content = (report(run, args.publish_evidence) if args.command == "report" else
                       interview_handoff(run, args.candidate, args.test))
            if args.output:
                check_output(args.output, state_dir, args.command)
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
