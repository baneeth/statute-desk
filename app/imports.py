"""Preview official source uploads and atomically index confirmed documents."""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse

from app.db import get_connection
from app.parser import ParsedDocument, ParsedSection, chunk_section, parse_it_act, parse_dpdp_act, pymupdf
from app.security import owner

TITLES = {"IT Act": "The Information Technology Act, 2000", "DPDP Act": "The Digital Personal Data Protection Act, 2023",
    "IT Rules": "Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021",
    "DPDP Rules": "Digital Personal Data Protection Rules, 2025"}
ORDINALS = {word: str(i) for i, word in enumerate(["FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH"], 1)}


def parse_numbered_text(text: str, act: str, filename: str) -> ParsedDocument:
    """Accept monotonically numbered top-level provisions, retaining all intervening text."""
    sections = []
    current = None
    chapter = "Rules" if act.endswith("Rules") else "Sections"
    last_base = 0
    last_suffix = ""
    in_schedules = False
    heading_open = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        schedule = re.fullmatch(r"(?:THE\s+)?(?:(FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH)\s+)?SCHEDULE", line)
        if schedule:
            in_schedules = True
            number = "Schedule" + (" " + ORDINALS[schedule[1]] if schedule[1] else "")
            current = ParsedSection(act, number, line, "Schedules", line, is_schedule=True, sort_order=len(sections)+1)
            sections.append(current)
            continue
        if not in_schedules and re.fullmatch(r"(?:PART|CHAPTER)\s+[IVXLC]+", line):
            chapter = line
            current = None
            continue
        match = re.match(r"^(?:\d+\[)?(\d{1,3})([A-Z]?)\.\s*(.+)", line) if not in_schedules else None
        if match:
            base, suffix = int(match[1]), match[2]
            valid = base == last_base + 1 or (base == last_base and suffix and suffix > last_suffix)
            if valid:
                number = str(base) + suffix
                # A heading can wrap; append its remainder on following lines without dropping text.
                title = re.split(r"[—–]|\.\s*[-—–]", match[3], maxsplit=1)[0].strip()
                if title.startswith("(1) Due diligence"):
                    title = "Due diligence by an intermediary"
                current = ParsedSection(act, number, title, chapter, number + ". " + match[3], sort_order=len(sections)+1)
                heading_open = not re.search(r"[—–]", match[3]) and not match[3].startswith("(1)")
                sections.append(current)
                last_base, last_suffix = base, suffix
                continue
        if current:
            current.text += "\n" + line
            if not current.is_schedule and heading_open:
                current.title = (current.title + " " + re.split(r"[—–]", line)[0]).strip().rstrip(".")
                if re.search(r"[—–]", line) or len(current.title) > 250:
                    heading_open = False
    if not sections or not any(s.section_number == "1" for s in sections):
        raise ValueError("No reliable numbered provisions found. Use an official text PDF or HTML with numbered headings.")
    return ParsedDocument(act, TITLES[act], filename, sections)


def parse_source(path: Path, act: str) -> ParsedDocument:
    if act not in TITLES:
        raise ValueError("Choose one of the supported Acts or rule sets.")
    if path.suffix.lower() in {".html", ".htm"}:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(path.read_bytes(), "html.parser")
        for el in soup(["script", "style", "nav", "footer"]):
            el.decompose()
        text = soup.get_text("\n", strip=True)
        text = re.sub(r"(?im)^\s*(?:section|rule)\s+(\d+[A-Z]?)\s*[.:—–-]?\s*", r"\1. ", text)
        return parse_numbered_text(text, act, path.name)
    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF or HTML files are supported.")
    if act == "IT Act":
        return parse_it_act(path)
    if act == "DPDP Act":
        return parse_dpdp_act(path)
    with pymupdf.open(path) as doc:
        pages = [p.get_text(sort=True) for p in doc]
    if act == "DPDP Rules":
        start = next((i for i, text in enumerate(pages) if "1. Short title and commencement" in text), None)
        if start is None:
            raise ValueError("English rule headings were not detected.")
        pages = pages[start:]
    # Keep amendment notes; remove only recurring page headers and standalone page numbers.
    lines = [line for page in pages for line in page.splitlines()
        if not re.fullmatch(r"\s*\d+\s*", line) and not re.search(r"THE GAZETTE OF INDIA|\[PART II|SEC\. 3\(i\)", line)]
    return parse_numbered_text("\n".join(lines), act, path.name)


def index_document(conn, document: ParsedDocument, embedder):
    """Compute embeddings before the transaction; preserve existing section IDs and user research."""
    texts, meta = [], []
    for section in document.sections:
        for index, text in enumerate(chunk_section(section)):
            texts.append(text)
            meta.append((section, index, text))
    vectors = np.asarray(embedder.encode(texts, normalize_embeddings=True, show_progress_bar=False), dtype=np.float32)
    if len(vectors) != len(texts) or not np.isfinite(vectors).all():
        raise ValueError("Embedding generation returned invalid vectors.")
    conn.execute("BEGIN IMMEDIATE")
    try:
        existing = conn.execute("SELECT id,section_number FROM sections WHERE act_code=?", (document.act_code,)).fetchall()
        old_numbers = {row["section_number"] for row in existing}
        new_numbers = {section.section_number for section in document.sections}
        if old_numbers - new_numbers:
            raise ValueError("The upload omits existing provisions. Import cancelled to preserve research and corpus integrity.")
        conn.execute("INSERT INTO documents(act_code,act_title,source_file) VALUES (?,?,?) ON CONFLICT(act_code) DO UPDATE SET act_title=excluded.act_title,source_file=excluded.source_file,ingested_at=datetime('now')", (document.act_code, document.act_title, document.source_file))
        did = conn.execute("SELECT id FROM documents WHERE act_code=?", (document.act_code,)).fetchone()[0]
        conn.execute("DELETE FROM chunks_fts WHERE act_code=?", (document.act_code,))
        conn.execute("DELETE FROM chunks WHERE act_code=?", (document.act_code,))
        section_ids = {}
        for section in document.sections:
            conn.execute("""INSERT INTO sections(document_id,act_code,section_number,title,chapter,text,is_omitted,is_schedule,sort_order)
                VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(act_code,section_number) DO UPDATE SET title=excluded.title,chapter=excluded.chapter,
                text=excluded.text,is_omitted=excluded.is_omitted,is_schedule=excluded.is_schedule,sort_order=excluded.sort_order""",
                (did, section.act_code, section.section_number, section.title, section.chapter, section.text, int(section.is_omitted), int(section.is_schedule), section.sort_order))
            section_ids[section.section_number] = conn.execute("SELECT id FROM sections WHERE act_code=? AND section_number=?", (document.act_code, section.section_number)).fetchone()[0]
        for i, (section, index, text) in enumerate(meta):
            sid = section_ids[section.section_number]
            cur = conn.execute("INSERT INTO chunks(section_id,act_code,section_number,chunk_index,text,embedding) VALUES (?,?,?,?,?,?)", (sid, document.act_code, section.section_number, index, text, vectors[i].tobytes()))
            conn.execute("INSERT INTO chunks_fts(chunk_id,section_id,act_code,section_number,title,text) VALUES (?,?,?,?,?,?)", (cur.lastrowid, sid, document.act_code, section.section_number, section.title, text))
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def register_imports(app, cfg, templates, get_embedder):
    folder = cfg.resolve_path(cfg.database.path).parent / "imports"
    folder.mkdir(exist_ok=True)

    @app.post("/imports/preview")
    async def preview(request: Request):
        form = await request.form()
        upload, act = form.get("file"), str(form.get("act_code", ""))
        url = str(form.get("source_url", ""))
        host = urlparse(url).hostname or ""
        if urlparse(url).scheme != "https" or not any(host == d or host.endswith("." + d) for d in ["indiacode.nic.in", "indiacode.gov.in", "egazette.gov.in", "meity.gov.in"]):
            raise HTTPException(422, "Provide an HTTPS source URL from India Code, e-Gazette or MeitY.")
        if not hasattr(upload, "read"):
            raise HTTPException(422, "Choose a PDF or HTML file.")
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in {".pdf", ".html", ".htm"}:
            raise HTTPException(422, "Choose a PDF or HTML file.")
        content = await upload.read(20 * 1024 * 1024 + 1)
        if not content or len(content) > 20 * 1024 * 1024:
            raise HTTPException(422, "The file must contain data and be 20 MB or smaller.")
        token = uuid.uuid4().hex
        path = folder / (token + suffix)
        path.write_bytes(content)
        try:
            doc = parse_source(path, act)
        except Exception as exc:
            path.unlink(missing_ok=True)
            raise HTTPException(422, "The document could not be parsed: " + str(exc)[:200])
        metadata = dict(owner=owner(request), source_url=url, file=path.name, act_code=act, sha256=hashlib.sha256(content).hexdigest(), created=time.time())
        (folder / (token + ".json")).write_text(json.dumps(metadata), encoding="utf-8")
        return templates.TemplateResponse(request=request, name="import_preview.html", context={"document": doc, "token": token, "metadata": metadata, "error": None})

    @app.post("/imports/{token}/confirm")
    def confirm(request: Request, token: str):
        if not re.fullmatch(r"[0-9a-f]{32}", token):
            raise HTTPException(404, "Import preview not found")
        meta_path = folder / (token + ".json")
        if not meta_path.exists():
            raise HTTPException(404, "Import preview not found")
        metadata = json.loads(meta_path.read_text())
        if metadata["owner"] != owner(request) or time.time() - metadata["created"] > 3600:
            raise HTTPException(404, "Import preview expired. Upload the source again.")
        path = folder / metadata["file"]
        doc = parse_source(path, metadata["act_code"])
        destination = cfg.resolve_path(cfg.corpus.dir) / path.name
        destination.parent.mkdir(exist_ok=True, parents=True)
        doc.source_file = destination.name
        conn = get_connection(cfg.resolve_path(cfg.database.path))
        try:
            with app.state.ingest_lock, app.state.inference_lock:
                # Retain a content-addressed source before committing the database; failed imports leave only an unused file.
                destination.write_bytes(path.read_bytes())
                index_document(conn, doc, get_embedder())
            destination.with_suffix(destination.suffix + ".source.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        except Exception as exc:
            return templates.TemplateResponse(request=request, name="import_preview.html", context={"document": doc, "token": token, "metadata": metadata, "error": "Import failed; the previous index was preserved. " + str(exc)[:200]}, status_code=422)
        finally:
            conn.close()
        meta_path.unlink(missing_ok=True)
        path.unlink(missing_ok=True)
        return RedirectResponse("/library", status_code=303)
