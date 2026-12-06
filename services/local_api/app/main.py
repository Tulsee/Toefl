"""FastAPI app: local API under /api and the built web app at /."""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from ipaddress import ip_address
from pathlib import Path
from typing import Any, Iterator, Literal
from urllib.parse import urlparse

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import coaching, config, content, daily_practice, db, draft_jobs, progress, scoring, sessions, study
from .profile import load_profile

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bandwise")
SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
SECTION_ORDER = ["reading", "listening", "writing", "speaking"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    conn = db.connect()
    try:
        db.migrate(conn)
        report = draft_jobs.recover(conn)
        log.info("Content: %s active groups from %s", report["active_groups"], ", ".join(report["imported"]) or "no packs")
        for skipped in report["skipped"]:
            log.warning("Pack %s was not imported: %s", skipped["id"], "; ".join(skipped["errors"][:3]))
        for leftover in config.recordings_dir().glob("*/.*.part") if config.recordings_dir().exists() else []:
            leftover.unlink(missing_ok=True)
    finally:
        conn.close()
    yield


app = FastAPI(title=f"{config.APP_NAME} local API", version=config.APP_VERSION, lifespan=lifespan)


@app.middleware("http")
async def local_only(request: Request, call_next):
    """Allow the configured hosts and limit LAN requests to the selected subnet."""
    host = (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]")
    lan = config.LAN_INTERFACE
    lan_host = str(lan.ip) if lan else None
    if host not in config.ALLOWED_HOSTS and host != lan_host:
        return JSONResponse({"detail": {"code": "forbidden_host", "message": "Forbidden host."}}, status_code=403)
    if lan:
        try:
            peer = ip_address(request.client.host) if request.client else None
        except ValueError:
            peer = None
        if peer is None or (not peer.is_loopback and peer not in lan.network):
            return JSONResponse({"detail": {"code": "forbidden_network", "message": "Connect to the same local network."}},
                                status_code=403)
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path.startswith("/api/"):
        origin = request.headers.get("origin")
        if origin and (
            origin != f"http://{request.headers['host']}" if host == lan_host
            else urlparse(origin).hostname not in config.ALLOWED_HOSTS
        ):
            return JSONResponse({"detail": {"code": "forbidden_origin", "message": "Forbidden origin."}},
                                status_code=403)
        if request.headers.get("x-bandwise") != "1":
            return JSONResponse({"detail": {"code": "missing_header", "message": "Missing client header."}},
                                status_code=403)
    return await call_next(request)


def get_db() -> Iterator[sqlite3.Connection]:
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


# --------------------------------------------------------------------------- models
class SettingsPatch(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    goal_overall: float | None = Field(default=None, ge=1, le=6)
    exam_date: str | None = None
    section_minimums: dict[str, float | None] | None = None
    onboarded: bool | None = None


class NewSession(BaseModel):
    kind: Literal["drill", "section", "form", "generated", "practice_form", "daily"]
    task: str | None = None
    section: str | None = None
    form_id: str | None = None
    mode: Literal["guided", "timed"] = "guided"
    skill: str | None = Field(default=None, min_length=1, max_length=80)
    level: content.Level | None = None
    unseen_only: bool = False


class ResponseIn(BaseModel):
    item_key: str
    value: Any = None
    request_id: str | None = Field(default=None, max_length=64)
    seq: int = 0


class SelfMarkIn(BaseModel):
    item_key: str
    score: int
    checks: dict[str, bool] = {}
    note: str = Field(default="", max_length=4000)


class BandsIn(BaseModel):
    reading: float
    listening: float
    writing: float
    speaking: float


class ResetIn(BaseModel):
    confirm: str


# --------------------------------------------------------------------------- app info
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "app": config.APP_NAME, "version": config.APP_VERSION}


@app.get("/api/bootstrap")
def bootstrap(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    profile = load_profile()
    tasks = [
        {"id": tid, "section": t["section"], "name": t["name"], "short": t["short"], "skills": t["skills"],
         "kind": "open" if tid in content.OPEN_TASKS else "objective"}
        for tid, t in profile["tasks"].items()
    ]
    sections = [{"id": sid, **s} for sid, s in profile["sections"].items()]
    return {
        "app": {"name": config.APP_NAME, "version": config.APP_VERSION},
        "profile": {"id": profile["id"], "name": profile["name"], "effective_date": profile["effective_date"],
                    "verified": profile["verified"], "sections": sections, "tasks": tasks},
        "settings": db.get_settings(conn),
        "content": {
            "groups": conn.execute("SELECT COUNT(*) FROM task_group WHERE active=1").fetchone()[0],
            "packs": conn.execute("SELECT COUNT(*) FROM content_pack").fetchone()[0],
        },
    }


@app.get("/api/settings")
def read_settings(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return db.get_settings(conn)


@app.put("/api/settings")
def write_settings(patch: SettingsPatch, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    data = patch.model_dump(exclude_unset=True)
    if "goal_overall" in data and data["goal_overall"] is not None:
        if (data["goal_overall"] * 2) % 1:
            raise HTTPException(422, {"code": "bad_goal", "message": "Use half-band steps (for example 5.5)."})
    if data.get("exam_date"):
        try:
            date.fromisoformat(data["exam_date"])
        except ValueError:
            raise HTTPException(422, {"code": "bad_date", "message": "Use a YYYY-MM-DD date."}) from None
    if "name" in data and data["name"] is not None:
        data["name"] = data["name"].strip()
    return db.put_settings(conn, data)


@app.get("/api/dashboard")
def get_dashboard(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return {**progress.dashboard(conn), "daily_practice": daily_practice.dashboard_card(conn)}


@app.get("/api/practice/filters")
def practice_filters(conn: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    return progress.practice_filters(conn)


@app.get("/api/mistakes")
def list_mistakes(conn: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    return progress.mistakes(conn)


class MistakeReviewIn(BaseModel):
    session_id: str
    item_key: str


@app.post("/api/mistakes/review")
def review_mistake(body: MistakeReviewIn, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, bool]:
    with db.tx(conn):
        row = conn.execute(
            """SELECT 1 FROM grade g JOIN session s ON s.id=g.session_id AND s.status='submitted'
               WHERE g.session_id=? AND g.item_key=? AND g.method='auto' AND g.correct=0
                 AND COALESCE(json_extract(g.detail, '$.skipped'), 0)=0""",
            (body.session_id, body.item_key),
        ).fetchone()
        if row is None:
            raise HTTPException(404, {"code": "mistake_not_found", "message": "Missed answer not found."})
        conn.execute("INSERT OR IGNORE INTO mistake_review(session_id, item_key) VALUES (?, ?)",
                     (body.session_id, body.item_key))
    return {"ok": True}


@app.get("/api/resources")
def list_resources() -> dict[str, Any]:
    path = config.CONTENT_DIR / "sources" / "catalog.json"
    if not path.is_file():
        return {"reviewed": None, "entries": []}
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/study/vocabulary")
def study_vocabulary(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return study.vocabulary_view(conn)


class KnownWordIn(BaseModel):
    word: str
    known: bool


@app.put("/api/study/vocabulary/known")
def mark_known_word(body: KnownWordIn, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, list[str]]:
    try:
        return {"known": study.set_known(conn, body.word, body.known)}
    except KeyError:
        raise HTTPException(404, {"code": "word_not_found", "message": "That word isn't in the word list."}) from None


@app.get("/api/study/grammar")
def study_grammar() -> dict[str, Any]:
    return study.grammar_view()


class DraftIn(BaseModel):
    task: str
    level: content.Level = "C1"
    topic: str = Field(min_length=1, max_length=120)


@app.get("/api/drafts")
def list_drafts(conn: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    return draft_jobs.history(conn)


@app.post("/api/drafts", status_code=202)
def request_draft(body: DraftIn, background: BackgroundTasks,
                  conn: sqlite3.Connection = Depends(get_db)) -> dict[str, str]:
    topic = body.topic.strip()
    if not topic:
        raise HTTPException(422, "Enter a topic for the new draft.")
    job_id = draft_jobs.start(conn, body.task, body.level, topic)
    background.add_task(draft_jobs.generate, job_id, body.task, body.level, topic)
    return {"id": job_id}


# --------------------------------------------------------------------------- library
def _lesson_files() -> list[tuple[str, str, Path]]:
    files = []
    for kind, folder in (("handbook", "handbook"), ("task", "lessons")):
        for path in sorted((config.CONTENT_DIR / folder).glob("*.md")):
            files.append((kind, path.stem, path))
    return files


def _title(markdown: str, fallback: str) -> str:
    for line in markdown.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


@app.get("/api/lessons")
def list_lessons() -> list[dict[str, Any]]:
    tasks = load_profile()["tasks"]
    out = []
    for kind, slug, path in _lesson_files():
        text = path.read_text(encoding="utf-8")
        entry: dict[str, Any] = {"slug": slug, "kind": kind, "title": _title(text, slug)}
        if kind == "task" and slug in tasks:
            entry.update(task=slug, section=tasks[slug]["section"])
        summary = next((l.strip() for l in text.splitlines()[1:] if l.strip() and not l.startswith("#")), "")
        entry["summary"] = summary[:220]
        out.append(entry)
    return out


@app.get("/api/lessons/{slug}")
def get_lesson(slug: str) -> dict[str, Any]:
    for kind, s, path in _lesson_files():
        if s == slug:
            text = path.read_text(encoding="utf-8")
            tasks = load_profile()["tasks"]
            return {"slug": s, "kind": kind, "title": _title(text, s), "markdown": text,
                    "task": s if s in tasks else None}
    raise HTTPException(404, {"code": "not_found", "message": "Lesson not found."})


@app.get("/api/tests")
def list_tests(include_practice: bool = False, conn: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    out = []
    for form in content.load_forms():
        reviewed = content.form_is_reviewed(conn, form)
        kind = form.get("kind", "mock")
        practice_only = kind == "mock" and (not reviewed or sessions.has_mock_practice(conn, form["id"]))
        if kind == "mock":
            if practice_only and not include_practice:
                continue
            if content.live_mock_errors(conn, form, reviewed_only=not practice_only):
                continue
        rows = conn.execute(
            "SELECT id, status FROM session WHERE form_id=? AND status IN ('active','submitted') ORDER BY created_at DESC",
            (form["id"],),
        ).fetchall()
        out.append({
            "id": form["id"],
            "kind": kind,
            "title": form["title"],
            "description": form.get("description", ""),
            "reviewed": reviewed,
            "practice_only": practice_only,
            "estimated_minutes": form.get("estimated_minutes"),
            "adaptive": any(p["module"] == "routing" for p in form["parts"]),
            "parts": [{"section": p["section"], "label": p["label"], "module": p["module"]} for p in form["parts"]],
            "completed": sum(1 for r in rows if r["status"] == "submitted"),
            "active_session_id": next((r["id"] for r in rows if r["status"] == "active"), None),
            "last_session_id": next((r["id"] for r in rows if r["status"] == "submitted"), None),
        })
    return out


@app.get("/api/content/status")
def content_status(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    packs = [
        {"id": r["id"], "title": r["title"], "version": r["version"], "imported_at": r["imported_at"],
         "groups": conn.execute("SELECT COUNT(*) FROM task_group WHERE pack_id=? AND active=1", (r["id"],)).fetchone()[0]}
        for r in conn.execute("SELECT * FROM content_pack ORDER BY id")
    ]
    by_state = {r["review_state"]: r["n"] for r in conn.execute(
        "SELECT review_state, COUNT(*) AS n FROM task_group WHERE active=1 GROUP BY review_state")}
    audio_missing = 0
    for r in conn.execute("SELECT id, revision, pack_id, task FROM task_group WHERE active=1"):
        if r["task"] in ("choose_response", "conversation", "announcement", "academic_talk"):
            group, pack_id = content.get_group(conn, r["id"], r["revision"])
            audio_missing += content.audio_ref(pack_id, r["id"], group) is None
    profile = load_profile()
    return {"packs": packs, "review_states": by_state, "listening_groups_without_audio": audio_missing,
            "profile": {"id": profile["id"], "name": profile["name"], "verified": profile["verified"]}}


@app.post("/api/content/reload")
def reload_content(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return content.sync_content(conn)


@app.get("/api/media/{pack_id}/{name}")
def media(pack_id: str, name: str) -> FileResponse:
    if not SAFE_NAME.match(pack_id) or not SAFE_NAME.match(name) or not name.endswith(".wav"):
        raise HTTPException(404)
    base = (config.CONTENT_DIR / "packs" / pack_id / "audio").resolve()
    path = (base / name).resolve()
    if base not in path.parents or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "max-age=86400"})


# --------------------------------------------------------------------------- sessions
@app.post("/api/sessions")
def new_session(body: NewSession, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, str]:
    if body.kind == "drill":
        if not body.task:
            raise HTTPException(422, {"code": "missing_task", "message": "Choose a task."})
        sid = sessions.create_drill(conn, body.task, body.mode, skill=body.skill,
                                    level=body.level, unseen_only=body.unseen_only)
    elif body.kind == "generated":
        sid = sessions.create_generated_drill(conn)
    elif body.kind == "daily":
        sid = daily_practice.start(conn)
    elif body.kind == "section":
        if body.section not in SECTION_ORDER:
            raise HTTPException(422, {"code": "missing_section", "message": "Choose a section."})
        sid = sessions.create_section_test(conn, body.section)
    else:
        if not body.form_id:
            raise HTTPException(422, {"code": "missing_form", "message": "Choose a test."})
        sid = sessions.create_form_session(conn, body.form_id, practice=body.kind == "practice_form")
    return {"id": sid}


@app.get("/api/sessions")
def all_sessions(conn: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    return sessions.list_sessions(conn)


@app.get("/api/sessions/{sid}")
def get_session(sid: str, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return sessions.session_state(conn, sid)


@app.post("/api/sessions/{sid}/parts/{idx}/start")
def start_part(sid: str, idx: int, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return sessions.start_part(conn, sid, idx)


@app.put("/api/sessions/{sid}/responses")
def put_response(sid: str, body: ResponseIn, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return sessions.save_response(conn, sid, body.item_key, body.value, body.request_id, body.seq)


@app.post("/api/sessions/{sid}/recordings")
async def upload_recording(sid: str, item_key: str = Form(...), duration_ms: int | None = Form(default=None),
                           file: UploadFile = File(...), conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    data = await file.read(config.MAX_RECORDING_BYTES + 1)
    return sessions.save_recording(conn, sid, item_key, file.content_type or "", data, duration_ms)


@app.get("/api/recordings/{rid}")
def get_recording(rid: str, conn: sqlite3.Connection = Depends(get_db)) -> FileResponse:
    if not SAFE_NAME.match(rid):
        raise HTTPException(404)
    path, mime = sessions.recording_file(conn, rid)
    return FileResponse(path, media_type=mime)


@app.post("/api/sessions/{sid}/parts/{idx}/submit")
def submit(sid: str, idx: int, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return sessions.submit_part(conn, sid, idx)


@app.get("/api/sessions/{sid}/review")
def review(sid: str, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return sessions.session_review(conn, sid)


class CoachingIn(BaseModel):
    item_key: str = Field(min_length=3, max_length=150)


@app.post("/api/sessions/{sid}/coaching")
def coach(sid: str, body: CoachingIn, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    if not sessions.ITEM_KEY_RE.fullmatch(body.item_key):
        raise HTTPException(422, "Choose a response to review.")
    group_id, item_id = body.item_key.split(":", 1)
    result = sessions.session_review(conn, sid)
    group = next((g for p in result["parts"] for g in p["groups"] if g["id"] == group_id), None)
    if not group or group["task"] not in content.OPEN_TASKS or item_id not in group["item_ids"]:
        raise HTTPException(404, "Submit this response before asking for coaching.")
    if group["task"] in ("email", "academic_discussion"):
        text = group["responses"].get(item_id)
        if not isinstance(text, str) or not text.strip():
            raise HTTPException(422, "There is no written response to review.")
        return coaching.writing(group["stimulus"], text, group["task"])
    recording = conn.execute("SELECT path FROM recording WHERE session_id=? AND item_key=?",
                             (sid, body.item_key)).fetchone()
    if recording is None:
        raise HTTPException(422, "There is no recording to transcribe.")
    reference = next(i["text"] for i in group["items"] if i["id"] == item_id) if group["task"] == "listen_repeat" else None
    return coaching.speech(recording["path"], reference)


@app.post("/api/sessions/{sid}/self-marks")
def post_self_mark(sid: str, body: SelfMarkIn, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return sessions.self_mark(conn, sid, body.item_key, body.score, {"checks": body.checks, "note": body.note})


@app.post("/api/sessions/{sid}/discard")
def discard(sid: str, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, bool]:
    sessions.discard_session(conn, sid)
    return {"ok": True}


# --------------------------------------------------------------------------- scores and data
@app.post("/api/scores/overall")
def official_overall(bands: BandsIn) -> dict[str, Any]:
    try:
        overall = scoring.overall_band(bands.reading, bands.listening, bands.writing, bands.speaking)
    except ValueError as exc:
        raise HTTPException(422, {"code": "bad_band", "message": str(exc)}) from None
    return {"overall": overall, "cefr": scoring.cefr_for(overall)}


class OfficialResultIn(BandsIn):
    taken_on: date


@app.get("/api/scores/official")
def official_results(conn: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute("SELECT * FROM official_result ORDER BY taken_on DESC")]


@app.post("/api/scores/official")
def save_official_result(report: OfficialResultIn, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    taken_on = report.taken_on.isoformat()
    if report.taken_on > date.today() or taken_on < load_profile()["effective_date"]:
        raise HTTPException(422, "Enter a test date on or after the current format's start date and no later than today.")
    result = official_overall(report)
    conn.execute(
        """INSERT INTO official_result(taken_on, reading, listening, writing, speaking, overall, profile)
           VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(taken_on) DO UPDATE SET
           reading=excluded.reading, listening=excluded.listening, writing=excluded.writing,
           speaking=excluded.speaking, overall=excluded.overall, profile=excluded.profile""",
        (taken_on, report.reading, report.listening, report.writing, report.speaking,
         result["overall"], config.PROFILE_ID),
    )
    return result


@app.get("/api/data/export")
def export_data(conn: sqlite3.Connection = Depends(get_db)) -> Response:
    tables = ["meta", "session", "session_part", "response", "recording", "exposure", "grade", "mistake_review",
              "official_result", "daily_practice"]
    payload = {
        "app": config.APP_NAME, "version": config.APP_VERSION, "exported_at": db.iso(db.utcnow()),
        "note": "Recordings are stored as files in the data/recordings folder and are not included here.",
        "tables": {t: [dict(r) for r in conn.execute(f"SELECT * FROM {t}")] for t in tables},
    }
    return Response(json.dumps(payload, indent=2), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="bandwise-export.json"'})


@app.post("/api/data/reset")
def reset_data(body: ResetIn, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, bool]:
    if body.confirm != "RESET":
        raise HTTPException(422, {"code": "confirm", "message": "Type RESET to confirm."})
    with db.tx(conn):
        # Learning history only; profile settings (name, goal, exam date) are kept.
        for table in ("grade", "exposure", "recording", "response", "session_part", "session", "official_result"):
            conn.execute(f"DELETE FROM {table}")
        study.forget_known(conn)
    folder = config.recordings_dir()
    if folder.exists():
        for f in folder.rglob("*"):
            if f.is_file():
                f.unlink(missing_ok=True)
    return {"ok": True}


# --------------------------------------------------------------------------- web app
@app.get("/{full_path:path}", include_in_schema=False)
def web_app(full_path: str) -> Response:
    if full_path.startswith("api/"):
        raise HTTPException(404, {"code": "not_found", "message": "Unknown API route."})
    dist = config.WEB_DIST.resolve()
    if full_path:
        candidate = (dist / full_path).resolve()
        if dist in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
    index = dist / "index.html"
    if index.is_file():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return HTMLResponse(
        "<h1>Bandwise</h1><p>The web app has not been built yet. Run <code>setup.bat</code>.</p>", status_code=503
    )
