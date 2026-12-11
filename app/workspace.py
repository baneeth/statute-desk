"""Library, research matters, printable notes, evaluation and operational views."""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, FileResponse

from app.db import get_connection
from app.qa import answer_question, SECTION_NOTES
from app.security import owner

logger = logging.getLogger(__name__)


def section_url(act, number=None):
    return "/library/" + quote(act, safe="") + ("/" + quote(str(number), safe="") if number is not None else "")


def register_workspace(app, cfg, templates, get_embedder, get_llm):
    root = Path(__file__).resolve().parents[1]
    templates.env.globals.update(section_url=section_url, json_loads=json.loads, section_notes=SECTION_NOTES)
    app.state.inference_lock = threading.Lock()
    app.state.ingest_lock = threading.Lock()
    app.state.bundled_evaluation_path = root / "reports/evaluation-results.json"

    def source_metadata(filename):
        folder = cfg.resolve_path(cfg.corpus.dir)
        manifest = folder / "sources.json"
        if manifest.exists():
            for item in json.loads(manifest.read_text(encoding="utf-8")):
                if item.get("file") == filename:
                    return item
        sidecar = folder / (filename + ".source.json")
        return json.loads(sidecar.read_text(encoding="utf-8")) if sidecar.exists() else {}

    @contextmanager
    def database():
        conn = get_connection(cfg.resolve_path(cfg.database.path))
        try:
            yield conn
        finally:
            conn.close()

    def render(request, name, **context):
        status = context.pop("status_code", 200)
        return templates.TemplateResponse(request=request, name=name, context=context, status_code=status)

    def thread_row(conn, tid, request):
        row = conn.execute("SELECT * FROM threads WHERE id=? AND owner=?", (tid, owner(request))).fetchone()
        if not row:
            raise HTTPException(404, "Research thread not found")
        return row

    @app.get("/health")
    def health():
        try:
            with database() as conn:
                conn.execute("SELECT 1 FROM sections LIMIT 1").fetchone()
            return {"status": "ok", "version": "1.0.0", "model_check": "/status (login required)"}
        except sqlite3.Error:
            return JSONResponse({"status": "database unavailable"}, status_code=503)

    @app.get("/library", response_class=HTMLResponse)
    def library(request: Request, q: str = ""):
        if len(q) > 300:
            raise HTTPException(422, "Search must be 300 characters or fewer.")
        with database() as conn:
            docs = conn.execute("SELECT d.*,COUNT(s.id) AS section_count FROM documents d LEFT JOIN sections s ON s.document_id=d.id GROUP BY d.id ORDER BY d.act_code").fetchall()
            hits = conn.execute("SELECT * FROM sections WHERE instr(lower(title || ' ' || text), lower(?))>0 ORDER BY act_code,sort_order LIMIT 100", (q.strip(),)).fetchall() if q.strip() else []
            return render(request, "library.html", documents=docs, hits=hits, query=q, selected=None, groups={})

    @app.get("/library/{act}", response_class=HTMLResponse)
    def document(request: Request, act: str):
        with database() as conn:
            doc = conn.execute("SELECT * FROM documents WHERE act_code=?", (act,)).fetchone()
            if not doc:
                raise HTTPException(404, "Document not found")
            groups = {}
            for row in conn.execute("SELECT * FROM sections WHERE act_code=? ORDER BY sort_order", (act,)):
                groups.setdefault(row["chapter"] or "Schedules and annexures", []).append(row)
            return render(request, "library.html", documents=[], hits=[], query="", selected=doc, groups=groups, metadata=source_metadata(doc["source_file"]))

    @app.get("/library/{act}/{section}", response_class=HTMLResponse)
    def section(request: Request, act: str, section: str):
        with database() as conn:
            row = conn.execute("SELECT * FROM sections WHERE act_code=? AND section_number=?", (act, section)).fetchone()
            if not row:
                raise HTTPException(404, "Section not found")
            threads = conn.execute("SELECT * FROM threads WHERE owner=? ORDER BY created_at DESC,id DESC", (owner(request),)).fetchall()
            doc = conn.execute("SELECT * FROM documents WHERE act_code=?", (act,)).fetchone()
            return render(request, "section.html", section=row, threads=threads, document=doc, metadata=source_metadata(doc["source_file"]))

    @app.get("/sources/{act}")
    def source(request: Request, act: str):
        with database() as conn:
            doc = conn.execute("SELECT source_file FROM documents WHERE act_code=?", (act,)).fetchone()
        if not doc:
            raise HTTPException(404, "Source not found")
        folder = cfg.resolve_path(cfg.corpus.dir).resolve()
        path = (folder / doc["source_file"]).resolve()
        if path.parent != folder or not path.is_file():
            raise HTTPException(404, "Original source is unavailable")
        return FileResponse(path, filename=path.name)

    @app.get("/threads", response_class=HTMLResponse)
    def threads(request: Request):
        with database() as conn:
            rows = conn.execute("SELECT * FROM threads WHERE owner=? ORDER BY id DESC", (owner(request),)).fetchall()
            return render(request, "threads.html", threads=rows, error=None)

    @app.post("/threads", response_class=HTMLResponse)
    async def create_thread(request: Request):
        form = await request.form()
        name = str(form.get("name", "")).strip()
        with database() as conn:
            if not name or len(name) > 120:
                rows = conn.execute("SELECT * FROM threads WHERE owner=? ORDER BY id DESC", (owner(request),)).fetchall()
                return render(request, "threads.html", threads=rows,
                    error="Enter a thread name between 1 and 120 characters.", status_code=422)
            cur = conn.execute("INSERT INTO threads(owner,name) VALUES (?,?)", (owner(request), name))
            conn.commit()
            return RedirectResponse(f"/threads/{cur.lastrowid}", status_code=303)

    def thread_context(conn, tid, request):
        thread = thread_row(conn, tid, request)
        entries = conn.execute("SELECT e.*,a.question,a.answer_text,a.citations_json,a.refused FROM thread_entries e JOIN answers a ON a.id=e.answer_id WHERE thread_id=? ORDER BY e.id", (tid,)).fetchall()
        pins = conn.execute("SELECT p.*,s.act_code,s.section_number,s.title FROM pins p JOIN sections s ON s.id=p.section_id WHERE p.thread_id=? ORDER BY s.act_code,s.sort_order", (tid,)).fetchall()
        return dict(thread=thread, entries=entries, pins=pins)

    @app.get("/threads/{tid}", response_class=HTMLResponse)
    def show_thread(request: Request, tid: int):
        with database() as conn:
            return render(request, "thread.html", **thread_context(conn, tid, request))

    @app.post("/threads/{tid}/entries")
    async def save_answer(request: Request, tid: int):
        form = await request.form()
        try:
            answer_id = int(str(form.get("answer_id", "")))
        except ValueError:
            raise HTTPException(422, "Choose a saved answer.")
        with database() as conn:
            thread_row(conn, tid, request)
            answer = conn.execute("SELECT a.* FROM answers a JOIN answer_owners o ON o.answer_id=a.id WHERE a.id=? AND o.owner=?", (answer_id, owner(request))).fetchone()
            if not answer:
                raise HTTPException(404, "Answer not found in your research history")
            sources = []
            snapshots = {(h["act_code"], h["section_number"]): h for h in json.loads(answer["retrieved_sections_json"])}
            for cite in json.loads(answer["citations_json"]):
                row = snapshots.get((cite["act_code"], cite["section_number"]))
                if not row or "text" not in row:
                    raise HTTPException(409, "This older answer has no source snapshot. Run the question again before saving.")
                sources.append({key: row[key] for key in ["act_code", "section_number", "title", "text"]})
            conn.execute("INSERT OR IGNORE INTO thread_entries(thread_id,answer_id,sources_json) VALUES (?,?,?)", (tid, answer_id, json.dumps(sources, ensure_ascii=False)))
            conn.commit()
        return RedirectResponse(f"/threads/{tid}", status_code=303)

    @app.post("/threads/{tid}/pins")
    async def pin_section(request: Request, tid: int):
        form = await request.form()
        try:
            sid = int(str(form.get("section_id", "")))
        except ValueError:
            raise HTTPException(422, "Choose a section to pin.")
        with database() as conn:
            thread_row(conn, tid, request)
            row = conn.execute("SELECT text FROM sections WHERE id=?", (sid,)).fetchone()
            if not row:
                raise HTTPException(404, "Section not found")
            conn.execute("INSERT OR IGNORE INTO pins(thread_id,section_id,text_snapshot) VALUES (?,?,?)", (tid, sid, row["text"]))
            conn.commit()
        return RedirectResponse(f"/threads/{tid}", status_code=303)

    @app.post("/threads/{tid}/pins/{sid}/remove")
    def unpin(request: Request, tid: int, sid: int):
        with database() as conn:
            thread_row(conn, tid, request)
            conn.execute("DELETE FROM pins WHERE thread_id=? AND section_id=?", (tid, sid))
            conn.commit()
        return RedirectResponse(f"/threads/{tid}", status_code=303)

    @app.get("/threads/{tid}/note", response_class=HTMLResponse)
    def research_note(request: Request, tid: int):
        with database() as conn:
            return render(request, "note.html", **thread_context(conn, tid, request))

    @app.get("/status", response_class=HTMLResponse)
    def status(request: Request):
        import urllib.request
        import urllib.error
        with database() as conn:
            count = conn.execute("SELECT COUNT(*) FROM sections").fetchone()[0]
            events = conn.execute("SELECT * FROM usage_events WHERE owner=? ORDER BY id DESC LIMIT 100", (owner(request),)).fetchall()
        model_status = "Not checked"
        try:
            # Configuration is local administrator input; this is not a user-controlled URL.
            url = cfg.llm.base_url.rstrip("/") + "/models"
            req = urllib.request.Request(url, headers={"Authorization": "Bearer " + cfg.llm.api_key})
            with urllib.request.urlopen(req, timeout=3) as response:
                models = json.load(response)
            names = [m.get("id") for m in models.get("data", [])]
            model_status = "Available" if cfg.llm.model in names else "Endpoint reachable; configured model absent"
        except Exception:
            model_status = "Endpoint unavailable. Start the configured model service."
        endpoint = urlsplit(cfg.llm.base_url)
        safe_endpoint = urlunsplit((endpoint.scheme, endpoint.netloc.rsplit("@", 1)[-1], endpoint.path, "", ""))
        return render(request, "status.html", count=count, events=events, config=cfg, model_status=model_status, safe_endpoint=safe_endpoint)

    def run_evaluation(run_id):
        results = []
        try:
            questions = json.loads((root / "eval/questions.json").read_text(encoding="utf-8"))
            for item in questions:
                started = time.monotonic()
                record = dict(id=item["id"], question=item["question"], expected_sections=item["expected_sections"], should_refuse=item["should_refuse"])
                try:
                    with database() as conn:
                        with app.state.inference_lock:
                            response = answer_question(conn, item["question"], get_embedder(), get_llm(), cfg)
                    actual = {c["act_code"] + ":" + c["section_number"] for c in response.citations}
                    expected = set(item["expected_sections"])
                    record.update(status="refused" if response.refused else "answered", citations=sorted(actual), answer=response.answer_text,
                        citation_recall=len(actual & expected) / len(expected) if expected else None,
                        passed=response.refused if item["should_refuse"] else (not response.refused and expected.issubset(actual)))
                except Exception as exc:
                    logger.exception("Evaluation item failed")
                    record.update(status="error", error=type(exc).__name__, passed=False)
                record["elapsed_seconds"] = round(time.monotonic() - started, 2)
                results.append(record)
                with database() as conn:
                    conn.execute("UPDATE evaluation_runs SET results_json=? WHERE id=?", (json.dumps(results), run_id))
                    conn.commit()
            state = "completed"
        except Exception:
            logger.exception("Evaluation failed")
            state = "failed"
        with database() as conn:
            conn.execute("UPDATE evaluation_runs SET status=? WHERE id=?", (state, run_id))
            conn.commit()

    @app.get("/evaluation", response_class=HTMLResponse)
    def evaluation(request: Request):
        with database() as conn:
            runs = conn.execute("SELECT * FROM evaluation_runs WHERE owner=? ORDER BY id DESC LIMIT 20", (owner(request),)).fetchall()
        questions = json.loads((root / "eval/questions.json").read_text(encoding="utf-8"))
        try:
            bundled = json.loads(app.state.bundled_evaluation_path.read_text(encoding="utf-8"))
            bundled_available = bundled.get("status") == "completed" and len(bundled.get("results", [])) == len(questions)
        except (OSError, ValueError):
            bundled_available = False
        return render(request, "evaluation.html", runs=runs, questions=questions, bundled_available=bundled_available, error=None)

    @app.post("/evaluation")
    def start_evaluation(request: Request):
        with database() as conn:
            # Serialize creation as well as inference; two browser submissions cannot start duplicate jobs.
            conn.execute("BEGIN IMMEDIATE")
            active = conn.execute("SELECT id FROM evaluation_runs WHERE status='running'").fetchone()
            if active:
                raise HTTPException(409, "An evaluation is already running. Open Evaluation to follow its progress.")
            cur = conn.execute("INSERT INTO evaluation_runs(owner,status,model) VALUES (?,'running',?)", (owner(request), cfg.llm.model))
            rid = cur.lastrowid
            conn.commit()
        threading.Thread(target=run_evaluation, args=(rid,), daemon=True).start()
        return RedirectResponse(f"/evaluation/{rid}", status_code=303)

    def load_bundled_evaluation():
        try:
            data = json.loads(app.state.bundled_evaluation_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise HTTPException(404, "No completed bundled evaluation is available.")
        if data.get("status") != "completed" or len(data.get("results", [])) != 40:
            raise HTTPException(404, "The bundled evaluation is not complete.")
        return data

    @app.get("/evaluation/bundled", response_class=HTMLResponse)
    def bundled_evaluation(request: Request):
        data = load_bundled_evaluation()
        return render(request, "evaluation_result.html",
            run=dict(id="bundled", model=data.get("model"), status="Bundled measured run"),
            results=data["results"], accuracy=data.get("citation_accuracy"), refusal_rate=data.get("correct_refusal_rate"))

    @app.get("/evaluation/bundled/json")
    def bundled_evaluation_json(request: Request):
        return JSONResponse(load_bundled_evaluation(), headers={"Content-Disposition": 'attachment; filename="bundled-evaluation.json"'})

    @app.get("/evaluation/{rid}", response_class=HTMLResponse)
    def evaluation_result(request: Request, rid: int):
        with database() as conn:
            run = conn.execute("SELECT * FROM evaluation_runs WHERE id=? AND owner=?", (rid, owner(request))).fetchone()
        if not run:
            raise HTTPException(404, "Evaluation not found")
        results = json.loads(run["results_json"])
        supported = [r for r in results if not r["should_refuse"]]
        unsupported = [r for r in results if r["should_refuse"]]
        return render(request, "evaluation_result.html", run=run, results=results,
            accuracy=100 * sum(r["passed"] for r in supported) / len(supported) if supported else None,
            refusal_rate=100 * sum(r["status"] == "refused" for r in unsupported) / len(unsupported) if unsupported else None)

    @app.get("/evaluation/{rid}/json")
    def evaluation_json(request: Request, rid: int):
        with database() as conn:
            run = conn.execute("SELECT * FROM evaluation_runs WHERE id=? AND owner=?", (rid, owner(request))).fetchone()
        if not run:
            raise HTTPException(404, "Evaluation not found")
        return JSONResponse(dict(run), headers={"Content-Disposition": f'attachment; filename="evaluation-{rid}.json"'})
