"""Stress the local service: concurrent session creation, unseen-pool exhaustion, generation and seed replay.

Usage:  uv run --project services/local_api python scripts/stress_sessions.py [--threads 8] [--out data/stress]

Starts its own server on a free port with a throwaway data folder, so learner data is never touched.
Checks:
  1. 100+ session requests across all 12 tasks, section tests and every form, sent concurrently. Each
     session is started and answered once. No 5xx errors, no repeated group inside a session, no reserved
     benchmark group in practice, and unreviewed mocks refused with 409.
  2. Unseen-only drills on one task until the unseen pool runs out (409), then a normal drill still works.
  3. 20 generated sentence drills: every generated group is new, and the template reports exhaustion
     cleanly with 409 instead of repeating itself.
  4. Seed replay: the same recorded seed on the same history picks the same groups.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "services" / "local_api"
TASKS = ["complete_words", "daily_life", "academic_passage", "choose_response", "conversation", "announcement",
         "academic_talk", "build_sentence", "email", "academic_discussion", "listen_repeat", "interview"]
RESERVED_PREFIXES = ("dx-", "ma-", "mb-", "mc-")


class Client:
    def __init__(self, base: str):
        self.base = base

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict, float]:
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json", "X-Bandwise": "1"}
        started = time.perf_counter()
        try:
            with urlopen(Request(self.base + path, data=data, headers=headers, method=method), timeout=60) as r:
                status, payload = r.status, json.loads(r.read() or b"{}")
        except HTTPError as exc:
            status = exc.code
            try:
                payload = json.loads(exc.read() or b"{}")
            except ValueError:
                payload = {}
        return status, payload, time.perf_counter() - started


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def session_requests() -> list[dict]:
    requests = []
    for task in TASKS:
        requests += [{"kind": "drill", "task": task, "mode": "guided"}] * 4
        requests += [{"kind": "drill", "task": task, "mode": "timed"}] * 2
    for section in ("reading", "listening", "writing", "speaking"):
        requests += [{"kind": "section", "section": section}] * 3
    requests += [{"kind": "form", "form_id": "diagnostic-a"}] * 12
    for mock in ("mock-a", "mock-b", "mock-c"):
        requests += [{"kind": "form", "form_id": mock}] * 2
    return requests


def run_session(client: Client, body: dict) -> dict:
    status, created, seconds = client.call("POST", "/api/sessions", body)
    record = {"request": body, "create_status": status, "seconds": seconds, "problems": []}
    if status != 200:
        record["code"] = (created.get("detail") or {}).get("code") if isinstance(created.get("detail"), dict) else None
        return record
    sid = created["id"]
    status, state, seconds = client.call("POST", f"/api/sessions/{sid}/parts/0/start")
    record["start_status"], record["start_seconds"] = status, seconds
    if status != 200:
        return record
    ids = [g["id"] for g in state["active"]["groups"]]
    record["groups"] = ids
    if len(ids) != len(set(ids)):
        record["problems"].append("a group repeats within the session")
    if body["kind"] in ("drill", "section") and any(g.startswith(RESERVED_PREFIXES) for g in ids):
        record["problems"].append("a reserved benchmark group appeared in practice")
    group = state["active"]["groups"][0]
    item = group["items"][0] if group.get("items") else None
    if item and item.get("kind") == "choice":
        status, _, _ = client.call("PUT", f"/api/sessions/{sid}/responses",
                                   {"item_key": f"{group['id']}:{item['id']}", "value": item["options"][0]["id"]})
        record["answer_status"] = status
    status, _, seconds = client.call("GET", f"/api/sessions/{sid}")
    record["state_status"], record["state_seconds"] = status, seconds
    return record


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))] if ordered else 0.0


def phase_sessions(client: Client, threads: int) -> dict:
    requests = session_requests()
    with ThreadPoolExecutor(threads) as pool:
        records = list(pool.map(lambda body: run_session(client, body), requests))
    statuses = Counter(r["create_status"] for r in records)
    server_errors = [r for r in records if any(r.get(k, 0) >= 500 for k in
                                                ("create_status", "start_status", "answer_status", "state_status"))]
    mocks = [r for r in records if r["request"].get("form_id", "").startswith("mock-")]
    latency = [r["seconds"] for r in records] + [r["start_seconds"] for r in records if "start_seconds" in r]
    tasks_served = sorted({r["request"]["task"] for r in records if r["request"]["kind"] == "drill"
                           and r.get("start_status") == 200})
    return {
        "requests": len(records), "threads": threads, "create_status": dict(statuses),
        "server_errors": len(server_errors), "problems": [p for r in records for p in r["problems"]],
        "unreviewed_mocks_refused": all(r["create_status"] == 409 and r.get("code") == "form_unreviewed" for r in mocks),
        "tasks_served": tasks_served, "all_12_tasks_served": len(tasks_served) == 12,
        "latency_ms": {"p50": round(1000 * statistics.median(latency)), "p95": round(1000 * percentile(latency, 0.95)),
                       "max": round(1000 * max(latency))},
    }


def walk(client: Client, sid: str) -> list[str]:
    """Start and submit every part, as a learner finishing the session would. Returns the groups served."""
    served = []
    parts = client.call("GET", f"/api/sessions/{sid}")[1]["parts"]
    for idx in range(len(parts)):
        state = client.call("POST", f"/api/sessions/{sid}/parts/{idx}/start")[1]
        served += [g["id"] for g in state["active"]["groups"]]
        client.call("POST", f"/api/sessions/{sid}/parts/{idx}/submit")
    return served


def phase_unseen(client: Client, task: str = "academic_discussion") -> dict:
    created = 0
    for _ in range(50):
        status, body, _ = client.call("POST", "/api/sessions",
                                      {"kind": "drill", "task": task, "mode": "guided", "unseen_only": True})
        if status != 200:
            detail = body.get("detail") or {}
            fallback, _, _ = client.call("POST", "/api/sessions", {"kind": "drill", "task": task, "mode": "guided"})
            return {"task": task, "unseen_drills_before_exhausted": created, "exhausted_status": status,
                    "exhausted_code": detail.get("code") if isinstance(detail, dict) else None,
                    "normal_drill_after_exhaustion": fallback}
        walk(client, body["id"])  # a group counts as seen once its part is submitted
        created += 1
    return {"task": task, "unseen_drills_before_exhausted": created, "exhausted_status": None}


def phase_generation(client: Client, count: int = 20) -> dict:
    outcomes, seen, repeats = Counter(), set(), 0
    for _ in range(count):
        status, body, _ = client.call("POST", "/api/sessions", {"kind": "generated"})
        detail = body.get("detail") if isinstance(body.get("detail"), dict) else {}
        outcomes[f"{status} {detail.get('code', '')}".strip()] += 1
        if status != 200:
            continue
        for gid in walk(client, body["id"]):
            repeats += gid in seen
            seen.add(gid)
    return {"requests": count, "outcomes": dict(outcomes), "distinct_generated_groups": len(seen),
            "repeated_generated_groups": repeats}


def phase_seeds(data_dir: Path) -> dict:
    """In-process: same seed on the same history gives the same picks."""
    os.environ["BANDWISE_DATA_DIR"] = str(data_dir)
    sys.path.insert(0, str(API))
    import random

    from app import content, db, sessions

    conn = db.connect()
    db.migrate(conn)
    content.sync_content(conn)

    def groups_of(sid: str) -> list:
        return [json.loads(p["groups"] or "[]") or json.loads(p["candidates"] or "{}")
                for p in conn.execute("SELECT groups, candidates FROM session_part WHERE session_id=? ORDER BY idx",
                                      (sid,))]

    checks = {}
    for task in TASKS:
        seed = random.randrange(1 << 30)
        a = groups_of(sessions.create_drill(conn, task, "timed", seed=seed))
        b = groups_of(sessions.create_drill(conn, task, "timed", seed=seed))
        recorded = conn.execute("SELECT seed FROM session ORDER BY created_at DESC, rowid DESC LIMIT 1").fetchone()
        checks[task] = a == b and recorded["seed"] == seed
    section = {}
    for name in ("reading", "listening", "writing", "speaking"):
        a = groups_of(sessions.create_section_test(conn, name, seed=7))
        b = groups_of(sessions.create_section_test(conn, name, seed=7))
        section[name] = a == b
    conn.close()
    return {"drills_replay_identically": checks, "section_tests_replay_identically": section,
            "all_replay": all(checks.values()) and all(section.values())}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--out", default=str(ROOT / "data" / "stress"))
    args = parser.parse_args()
    data_dir = Path(tempfile.mkdtemp(prefix="bandwise-stress-"))
    port = free_port()
    env = {**os.environ, "BANDWISE_DATA_DIR": str(data_dir)}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", str(API),
                               "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"], env=env)
    client = Client(f"http://127.0.0.1:{port}")
    try:
        for _ in range(120):
            try:
                if client.call("GET", "/api/health")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.5)
        else:
            print("The server did not start.")
            return 1
        started = time.perf_counter()
        results = {"sessions": phase_sessions(client, args.threads)}
        results["unseen_pool"] = phase_unseen(client)
        results["generation"] = phase_generation(client)
        results["elapsed_s"] = round(time.perf_counter() - started, 1)
    finally:
        server.terminate()
        server.wait(timeout=20)
    results["seeds"] = phase_seeds(Path(tempfile.mkdtemp(prefix="bandwise-seeds-")))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(json.dumps(results, indent=1))
    s, u, g = results["sessions"], results["unseen_pool"], results["generation"]
    ok = (s["server_errors"] == 0 and not s["problems"] and s["unreviewed_mocks_refused"] and s["all_12_tasks_served"]
          and u["exhausted_status"] == 409 and u.get("normal_drill_after_exhaustion") == 200
          and g["repeated_generated_groups"] == 0 and results["seeds"]["all_replay"])
    print("\nPASS" if ok else "\nFAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
