"""FastAPI application serving the single-page cited legal research UI."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import time
import logging

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

from app.config import AppConfig, PROJECT_ROOT, load_config
from app.db import get_connection, init_db
from app.qa import LLMClientProtocol, OpenAICompatibleLLM, answer_question
from app.retrieval import EmbedderProtocol, load_embedder
from app.security import configure_security, owner
from app.workspace import register_workspace
from app.imports import register_imports

TEMPLATES_DIR = PROJECT_ROOT / "templates"


def create_app(
    config: AppConfig | None = None,
    embedder: EmbedderProtocol | None = None,
    llm: LLMClientProtocol | None = None,
) -> FastAPI:
    """Create the FastAPI app with optional injected dependencies for testing."""
    cfg = config or load_config()
    app = FastAPI(title="IT Act & DPDP Act Legal Research Assistant")
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    @app.exception_handler(StarletteHTTPException)
    async def visible_error(request: Request, exc: StarletteHTTPException):
        return templates.TemplateResponse(request=request, name="error.html", context={"message": exc.detail, "status": exc.status_code}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        return templates.TemplateResponse(request=request, name="error.html", context={"message": "Check the supplied fields and use a valid page address.", "status": 422}, status_code=422)

    app.state.config = cfg
    app.state.embedder = embedder
    app.state.llm = llm

    def _get_embedder() -> EmbedderProtocol:
        if app.state.embedder is None:
            app.state.embedder = load_embedder(cfg.embedding.model_name)
        return app.state.embedder

    def _get_llm() -> LLMClientProtocol:
        if app.state.llm is None:
            app.state.llm = OpenAICompatibleLLM(cfg)
        return app.state.llm

    configure_security(app, cfg, templates)
    register_workspace(app, cfg, templates, _get_embedder, _get_llm)
    register_imports(app, cfg, templates, _get_embedder)

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"question": "", "result": None, "error": None},
        )

    @app.post("/ask", response_class=HTMLResponse)
    def ask(request: Request, question: str = Form(...)) -> HTMLResponse:
        q = question.strip()
        if not q or len(q) > 4000:
            return templates.TemplateResponse(
                request=request,
                name="index.html",
                context={"question": q[:4000], "result": None, "error": "Enter a question between 1 and 4,000 characters."},
                status_code=422,
            )

        db_path = Path(cfg.resolve_path(cfg.database.path))
        conn = get_connection(db_path)
        init_db(conn)
        started = time.monotonic()
        status = "error"
        try:
            with app.state.inference_lock:
                res = answer_question(conn=conn, question=q, embedder=_get_embedder(), llm=_get_llm(), config=cfg)
            res.answer_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            conn.execute("INSERT INTO answer_owners(answer_id,owner) VALUES (?,?)", (res.answer_id, owner(request)))
            conn.commit()
            status = "refused" if res.refused else "answered"
            threads = conn.execute("SELECT * FROM threads WHERE owner=? ORDER BY id DESC", (owner(request),)).fetchall()
            return templates.TemplateResponse(
                request=request,
                name="index.html",
                context={"question": q, "result": res, "error": None, "threads": threads},
            )
        except Exception as exc:
            logging.getLogger(__name__).exception("Question processing failed")
            return templates.TemplateResponse(
                request=request,
                name="index.html",
                context={"question": q, "result": None, "error": "The research service could not complete this question. Check Status for model availability, then try again. No answer was generated."},
                status_code=503,
            )
        finally:
            conn.execute("INSERT INTO usage_events(owner,operation,elapsed_ms,status) VALUES (?,'question',?,?)",
                (owner(request), int((time.monotonic()-started)*1000), status))
            conn.commit()
            conn.close()

    return app


app = create_app()
