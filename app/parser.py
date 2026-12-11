"""Statutory PDF section parser for IT Act 2000 and DPDP Act 2023."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

# Prevent pymupdf 2.0 from auto-loading pymupdf.layout (ONNX BoxRFDGNN sessions),
# which we do not use and which deadlocks with torch during Windows process exit.
sys.modules.setdefault("pymupdf.layout", None)  # type: ignore[arg-type]
import pymupdf


@dataclass
class ParsedSection:
    """Structured representation of a statutory section or schedule."""

    act_code: str
    section_number: str
    title: str
    chapter: str | None
    text: str
    is_omitted: bool = False
    is_schedule: bool = False
    sort_order: int = 0


@dataclass
class ParsedDocument:
    """Parsed Act metadata and ordered list of sections/schedules."""

    act_code: str
    act_title: str
    source_file: str
    sections: list[ParsedSection]


_CLAUSE_START_RE = re.compile(
    r"^(?:\(\d+[A-Z]?\)|"
    r"\([a-z]{1,2}\)|"
    r"\([ivxlc]+\)|"
    r"\([A-Z]\)|"
    r"Provided\s+that|"
    r"Provided\s+further|"
    r"Explanation\.?|"
    r"Illustration\.?)",
)

_IT_SECTION_RE = re.compile(r"^\[?(\d{1,3}[A-Z]?)\.\s*(.+)$")
_IT_TITLE_SPLIT_RE = re.compile(r"^(.+?)\.?\]?\s*(?:—|–|-)\s*(.*)$")
_IT_SCHEDULE_RE = re.compile(
    r"^\[?THE\s+(FIRST|SECOND|THIRD|FOURTH)\s+SCHEDULE\.?\]?\s*(.*)$"
)
_IT_OMITTED_RE = re.compile(r"\b(?:Omitted|Repealed)\s+by\b", re.IGNORECASE)
_IT_CHAPTER_RE = re.compile(r"^\[?CHAPTER\s*([IVXLC0-9]+[A-Z]?)$")

_DPDP_SECTION_RE = re.compile(r"^(\d{1,3}[A-Z]?)\.\s+(.+)$")
_DPDP_CHAPTER_RE = re.compile(r"^CHAPTER\s+([IVXLC0-9]+)$")
_DPDP_CITATION_MARGIN_RE = re.compile(r"^\d+\s+of\s+\d{4}\.?$")
_DPDP_FOOTER_NOISE_RE = re.compile(
    r"^(?:DR\.\s*REETA\s+VASISHTA|Secretary\s+to\s+the\s+Govt|UPLOADED\s+BY|"
    r"AND\s+PUBLISHED\s+BY|MGIPMRND|Kshitiz|Mohan|Digitally\s+signed|"
    r"by\s+Kshitiz|Date:|—+)$",
    re.IGNORECASE,
)

_SCHEDULE_ORDINAL_MAP = {
    "FIRST": "Schedule 1",
    "SECOND": "Schedule 2",
    "THIRD": "Schedule 3",
    "FOURTH": "Schedule 4",
}


def normalize_text(text: str) -> str:
    """Normalize Gazette Unicode quotes, dashes, and whitespace."""
    replacements = {
        "\u2015": '"',
        "\u2016": '"',
        "\u201c": '"',
        "\u201d": '"',
        "\u2018": "'",
        "\u2019": "'",
        "\u00a0": " ",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return re.sub(r"[ \t]+", " ", text).strip()


def _strip_amendment_brackets(text: str) -> str:
    """Remove India Code amendment brackets [ ] and decorative horizontal rules."""
    text = re.sub(r"\[See\s+([^\]]+)\]", r"(See \1)", text)
    text = text.replace("[", "").replace("]", "")
    text = re.sub(r"_{3,}", "", text)
    return re.sub(r"[ \t]+\n", "\n", text).strip()


def _join_lines(lines: Iterable[str]) -> str:
    """Join wrapped PDF lines while preserving clause/proviso paragraph breaks."""
    paragraphs: list[str] = []
    for raw in lines:
        line = normalize_text(raw)
        if not line:
            continue
        if not paragraphs or _CLAUSE_START_RE.match(line):
            paragraphs.append(line)
        else:
            paragraphs[-1] = f"{paragraphs[-1]} {line}"
    return "\n".join(paragraphs).strip()


def _extract_it_body_lines(doc: pymupdf.Document) -> list[tuple[float, str]]:
    """Extract clean body lines from IT Act PDF, stripping TOC, page numbers, and footnotes."""
    start_page = 0
    for idx, page in enumerate(doc):
        txt = page.get_text("text")
        if "BE it enacted by Parliament" in txt or "ACT NO. 21 OF 2000" in txt:
            start_page = idx
            break

    body_lines: list[tuple[float, str]] = []
    for pno in range(start_page, len(doc)):
        page = doc[pno]
        page_lines: list[tuple[float, float, str]] = []
        for block in page.get_text("dict")["blocks"]:
            if block["type"] != 0:
                continue
            for line in block["lines"]:
                x0, y0, _, _ = line["bbox"]
                if y0 > 810:
                    continue
                max_size = max(s["size"] for s in line["spans"])
                if max_size < 10.5:
                    # Amendment footnotes and footnote continuation lines use 9pt/10pt font.
                    continue
                cleaned_spans = [
                    s["text"]
                    for s in line["spans"]
                    if not (s["size"] <= 8.0 and s["text"].strip().isdigit())
                ]
                text = normalize_text("".join(cleaned_spans))
                if text:
                    page_lines.append((y0, x0, text))
        page_lines.sort(key=lambda item: (round(item[0], 1), item[1]))
        for _, x0, text in page_lines:
            body_lines.append((x0, text))
    return body_lines


def _split_it_title_and_body(rest: str) -> tuple[str, str, bool]:
    """Extract section title, initial body text, and omitted flag from IT Act header line."""
    if _IT_OMITTED_RE.search(rest):
        m = re.match(r"^\[?([^\]]+?)\]?\s*((?:Omitted|Repealed)\s+by.*)$", rest, re.IGNORECASE)
        if m:
            title = m.group(1).rstrip(".").strip()
            return title, rest, True
        return rest.rstrip(".").strip(), rest, True

    m = _IT_TITLE_SPLIT_RE.match(rest)
    if m:
        title = re.sub(r"[\[\]]", "", m.group(1)).strip().rstrip(".").strip()
        body = m.group(2).strip()
        return title, body, False

    return rest.rstrip(".").strip(), "", False


def _is_it_section_start(text: str, x0: float) -> re.Match[str] | None:
    """Return regex match if line starts an IT Act statutory section (not a false number)."""
    m = _IT_SECTION_RE.match(text)
    if not m:
        return None
    sec_num, rest = m.group(1), m.group(2)
    digits = re.match(r"\d+", sec_num)
    if digits and int(digits.group(0)) > 200:
        return None
    if x0 < 80 or x0 > 100:
        return None
    if (
        re.search(r"(?:—|–)", rest)
        or rest.startswith("[")
        or _IT_OMITTED_RE.search(rest)
        or re.match(r"^[A-Z]", rest)
    ):
        return m
    return None


def parse_it_act(pdf_path: str | Path) -> ParsedDocument:
    """Parse the Information Technology Act, 2000 PDF into sections and schedules."""
    path = Path(pdf_path)
    with pymupdf.open(str(path)) as doc:
        lines = _extract_it_body_lines(doc)

    sections: list[ParsedSection] = []
    current_chapter: str | None = None
    in_body = False
    in_schedules = False

    cur_num: str | None = None
    cur_title: str = ""
    cur_chapter: str | None = None
    cur_lines: list[str] = []
    cur_omitted = False
    cur_schedule = False

    def flush_current() -> None:
        nonlocal cur_num, cur_title, cur_chapter, cur_lines, cur_omitted, cur_schedule
        if cur_num is None:
            return
        body_text = _join_lines(cur_lines)
        if not cur_omitted and _IT_OMITTED_RE.match(body_text):
            cur_omitted = True
        full_text = f"{cur_num}. {cur_title}\n{body_text}".strip() if not cur_schedule else f"{cur_title}\n{body_text}".strip()
        full_text = _strip_amendment_brackets(full_text)
        clean_title = _strip_amendment_brackets(cur_title)
        clean_chapter = _strip_amendment_brackets(cur_chapter) if cur_chapter else None
        sections.append(
            ParsedSection(
                act_code="IT Act",
                section_number=cur_num,
                title=clean_title,
                chapter=clean_chapter,
                text=full_text,
                is_omitted=cur_omitted,
                is_schedule=cur_schedule,
                sort_order=len(sections) + 1,
            )
        )
        cur_num = None
        cur_title = ""
        cur_lines = []
        cur_omitted = False
        cur_schedule = False

    i = 0
    while i < len(lines):
        x0, text = lines[i]

        if not in_body:
            if _IT_CHAPTER_RE.match(text) or text.startswith("1. Short title"):
                in_body = True
            else:
                i += 1
                continue

        # Schedule headings (First..Fourth Schedule)
        sched_m = _IT_SCHEDULE_RE.match(text)
        if sched_m:
            flush_current()
            in_schedules = True
            ordinal = sched_m.group(1)
            trailing = sched_m.group(2).strip()
            cur_num = _SCHEDULE_ORDINAL_MAP[ordinal]
            cur_title = f"THE {ordinal} SCHEDULE"
            cur_chapter = None
            cur_schedule = True
            cur_omitted = bool(_IT_OMITTED_RE.search(text))
            cur_lines = [text] if cur_omitted else ([trailing] if trailing else [])
            i += 1
            continue

        # Chapter headings
        chap_m = _IT_CHAPTER_RE.match(text)
        if not in_schedules and chap_m:
            chap_num = f"CHAPTER {chap_m.group(1)}"
            chap_name = ""
            if (
                i + 1 < len(lines)
                and lines[i + 1][1].isupper()
                and not _is_it_section_start(lines[i + 1][1], lines[i + 1][0])
            ):
                chap_name = lines[i + 1][1]
                i += 1
                if (
                    i + 1 < len(lines)
                    and lines[i + 1][1].isupper()
                    and not _is_it_section_start(lines[i + 1][1], lines[i + 1][0])
                    and not _IT_CHAPTER_RE.match(lines[i + 1][1])
                ):
                    chap_name = f"{chap_name} {lines[i + 1][1]}"
                    i += 1
            current_chapter = f"{chap_num}: {chap_name}".strip(": ")
            i += 1
            continue

        # Section headers (only before Schedules begin)
        if not in_schedules:
            sec_m = _is_it_section_start(text, x0)
            if sec_m:
                flush_current()
                cur_num = sec_m.group(1)
                rest = sec_m.group(2)
                # Merge wrapped multi-line section titles until title-body separator (– / —) or Omitted
                lookahead = 0
                while (
                    lookahead < 4
                    and i + 1 < len(lines)
                    and not _IT_OMITTED_RE.search(rest)
                    and not re.search(r"(?:—|–)", rest)
                    and not _IT_CHAPTER_RE.match(lines[i + 1][1])
                    and not _is_it_section_start(lines[i + 1][1], lines[i + 1][0])
                ):
                    i += 1
                    lookahead += 1
                    rest = f"{rest} {lines[i][1]}"
                title, first_body, is_omitted = _split_it_title_and_body(rest)
                cur_title = title
                cur_chapter = current_chapter
                cur_omitted = is_omitted
                cur_schedule = False
                cur_lines = [first_body] if first_body else []
                i += 1
                continue

        if cur_num is not None:
            # Handle multi-line omitted section titles like 50., 51., 52.
            if not cur_omitted and not cur_lines and _IT_OMITTED_RE.search(text):
                combined = f"{cur_title} {text}".strip()
                m = re.match(r"^\[?([^\]]+?)\]?\s*((?:Omitted|Repealed)\s+by.*)$", combined, re.IGNORECASE)
                if m:
                    cur_title = m.group(1).rstrip(".").strip()
                    cur_lines = [combined]
                else:
                    cur_lines.append(text)
                cur_omitted = True
            else:
                cur_lines.append(text)
        i += 1

    flush_current()
    return ParsedDocument(
        act_code="IT Act",
        act_title="The Information Technology Act, 2000",
        source_file=path.name,
        sections=sections,
    )


def _extract_dpdp_page_elements(
    page: pymupdf.Page, pno: int
) -> tuple[list[tuple[float, float, str]], list[tuple[float, str]]]:
    """Separate DPDP Act page into body lines and marginal section titles."""
    body_lines: list[tuple[float, float, str]] = []
    margin_lines: list[tuple[float, float, str]] = []

    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            x0, y0, _, _ = line["bbox"]
            if y0 < 85:
                continue
            if pno == 0 and y0 < 515:
                continue
            text = normalize_text("".join(s["text"] for s in line["spans"]))
            if not text:
                continue
            if _DPDP_FOOTER_NOISE_RE.match(text):
                continue

            max_size = max(s["size"] for s in line["spans"])
            if (x0 < 110 or x0 > 480) and max_size <= 8.5:
                if not _DPDP_CITATION_MARGIN_RE.match(text):
                    margin_lines.append((y0, x0, text))
            elif 115 <= x0 <= 480:
                body_lines.append((y0, x0, text))

    # Merge multi-line marginal titles on same side with small vertical gap
    margin_lines.sort(key=lambda item: (item[0], item[1]))
    merged_margins: list[tuple[float, str]] = []
    prev_y, prev_x = -999.0, -999.0
    for y0, x0, text in margin_lines:
        if merged_margins and abs(y0 - prev_y) < 14 and abs(x0 - prev_x) < 15:
            last_y, last_txt = merged_margins[-1]
            merged_margins[-1] = (last_y, f"{last_txt} {text}")
        else:
            merged_margins.append((y0, text))
        prev_y, prev_x = y0, x0

    body_lines.sort(key=lambda item: (round(item[0], 1), item[1]))
    return body_lines, merged_margins


def _parse_dpdp_schedule(page: pymupdf.Page) -> ParsedSection:
    """Reconstruct DPDP Act Schedule penalty table row-by-row using coordinates."""
    rows_y: list[tuple[float, str]] = []
    breach_items: list[tuple[float, str]] = []
    penalty_items: list[tuple[float, str]] = []

    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            x0, y0, _, _ = line["bbox"]
            if y0 < 190 or y0 > 555:
                continue
            text = normalize_text("".join(s["text"] for s in line["spans"]))
            if not text:
                continue
            if x0 < 160 and re.match(r"^\d+\.$", text):
                rows_y.append((y0, text))
            elif 160 <= x0 < 400:
                breach_items.append((y0, text))
            elif x0 >= 400:
                penalty_items.append((y0, text))

    rows_y.sort(key=lambda item: item[0])
    breach_items.sort(key=lambda item: item[0])
    penalty_items.sort(key=lambda item: item[0])

    row_records: dict[str, dict[str, list[str]]] = {
        num: {"breach": [], "penalty": []} for _, num in rows_y
    }

    def assign_to_row(y: float) -> str | None:
        best_num = None
        for ry, rnum in rows_y:
            if ry <= y + 6:
                best_num = rnum
            else:
                break
        return best_num

    for y, txt in breach_items:
        rnum = assign_to_row(y)
        if rnum:
            row_records[rnum]["breach"].append(txt)
    for y, txt in penalty_items:
        rnum = assign_to_row(y)
        if rnum:
            row_records[rnum]["penalty"].append(txt)

    formatted_rows = ["THE SCHEDULE (See section 33(1))"]
    for _, rnum in rows_y:
        breach = " ".join(row_records[rnum]["breach"])
        penalty = " ".join(row_records[rnum]["penalty"])
        formatted_rows.append(f"{rnum} {breach} — Penalty: {penalty}")

    return ParsedSection(
        act_code="DPDP Act",
        section_number="Schedule",
        title="THE SCHEDULE (Penalties under Section 33(1))",
        chapter=None,
        text=_strip_amendment_brackets("\n".join(formatted_rows)),
        is_omitted=False,
        is_schedule=True,
    )


def parse_dpdp_act(pdf_path: str | Path) -> ParsedDocument:
    """Parse the Digital Personal Data Protection Act, 2023 PDF into sections and Schedule."""
    path = Path(pdf_path)
    schedule_section: ParsedSection | None = None

    sections: list[ParsedSection] = []
    current_chapter: str | None = None
    in_body = False

    cur_num: str | None = None
    cur_title: str = ""
    cur_chapter: str | None = None
    cur_lines: list[str] = []

    def flush_current() -> None:
        nonlocal cur_num, cur_title, cur_chapter, cur_lines
        if cur_num is None:
            return
        body_text = _join_lines(cur_lines)
        title = _strip_amendment_brackets(cur_title or f"Section {cur_num}")
        full_text = _strip_amendment_brackets(f"{cur_num}. {title}\n{body_text}")
        clean_chapter = _strip_amendment_brackets(cur_chapter) if cur_chapter else None
        sections.append(
            ParsedSection(
                act_code="DPDP Act",
                section_number=cur_num,
                title=title,
                chapter=clean_chapter,
                text=full_text,
                is_omitted=False,
                is_schedule=False,
                sort_order=len(sections) + 1,
            )
        )
        cur_num = None
        cur_title = ""
        cur_lines = []

    with pymupdf.open(str(path)) as doc:
        for pno in range(len(doc)):
            page = doc[pno]
            body_lines, margin_titles = _extract_dpdp_page_elements(page, pno)

            if any("THE SCHEDULE" in txt for _, _, txt in body_lines):
                flush_current()
                schedule_section = _parse_dpdp_schedule(page)
                break

            i = 0
            while i < len(body_lines):
                y0, x0, text = body_lines[i]
                if not in_body:
                    if _DPDP_CHAPTER_RE.match(text) or text.startswith("1. "):
                        in_body = True
                    else:
                        i += 1
                        continue

                if _DPDP_CHAPTER_RE.match(text):
                    chap_num = text
                    chap_name = ""
                    if i + 1 < len(body_lines) and body_lines[i + 1][2].isupper():
                        chap_name = body_lines[i + 1][2]
                        i += 1
                        if (
                            i + 1 < len(body_lines)
                            and body_lines[i + 1][2].isupper()
                            and not _DPDP_SECTION_RE.match(body_lines[i + 1][2])
                        ):
                            chap_name = f"{chap_name} {body_lines[i + 1][2]}"
                            i += 1
                    current_chapter = f"{chap_num}: {chap_name}".strip(": ")
                    i += 1
                    continue

                sec_m = _DPDP_SECTION_RE.match(text) if 135 <= x0 <= 150 else None
                if sec_m:
                    sec_num = sec_m.group(1)
                    digits = re.match(r"\d+", sec_num)
                    if digits and int(digits.group(0)) <= 200:
                        flush_current()
                        cur_num = sec_num
                        cur_chapter = current_chapter
                        cur_lines = [sec_m.group(2)]
                        # Find closest marginal title near this section start y0
                        best_title = ""
                        best_dist = 30.0
                        for my, mtxt in margin_titles:
                            dist = abs(my - y0)
                            if dist < best_dist:
                                best_dist = dist
                                best_title = mtxt.rstrip(".")
                        cur_title = best_title
                        i += 1
                        continue

                if cur_num is not None:
                    cur_lines.append(text)
                i += 1

    flush_current()
    if schedule_section is not None:
        schedule_section.sort_order = len(sections) + 1
        sections.append(schedule_section)

    return ParsedDocument(
        act_code="DPDP Act",
        act_title="The Digital Personal Data Protection Act, 2023",
        source_file=path.name,
        sections=sections,
    )


def chunk_section(section: ParsedSection, max_chars: int = 1100) -> list[str]:
    """Split long sections along paragraph boundaries while keeping section header context."""
    if section.is_schedule:
        header = f"{section.act_code} {section.section_number} {section.title}."
    else:
        header = f"{section.act_code} s.{section.section_number} {section.title}."
    paragraphs = [p.strip() for p in section.text.split("\n") if p.strip()]
    if len(section.text) <= max_chars or len(paragraphs) <= 1:
        return [f"{header}\n{section.text}".strip()]

    chunks: list[str] = []
    current: list[str] = []
    current_len = len(header) + 1

    for para in paragraphs:
        if current and current_len + len(para) + 1 > max_chars:
            chunks.append(f"{header}\n" + "\n".join(current))
            # Keep 1-paragraph overlap when it fits reasonably
            overlap = current[-1] if len(current[-1]) < max_chars // 2 else ""
            current = [overlap, para] if overlap else [para]
            current_len = len(header) + 1 + sum(len(p) + 1 for p in current)
        else:
            current.append(para)
            current_len += len(para) + 1

    if current:
        chunks.append(f"{header}\n" + "\n".join(current))
    return chunks


def parse_corpus(corpus_dir: str | Path) -> list[ParsedDocument]:
    """Detect and parse IT Act 2000 and DPDP Act 2023 PDFs in corpus_dir."""
    cdir = Path(corpus_dir)
    docs: list[ParsedDocument] = []
    for pdf_path in sorted(cdir.glob("*.pdf")):
        with pymupdf.open(str(pdf_path)) as doc:
            sample_text = "\n".join(doc[i].get_text("text") for i in range(min(5, len(doc)))).upper()
        if "rules" in pdf_path.name.lower():
            from app.imports import parse_source
            code = "DPDP Rules" if "dpdp" in pdf_path.name.lower() else "IT Rules"
            docs.append(parse_source(pdf_path, code))
        elif "INFORMATION TECHNOLOGY ACT, 2000" in sample_text:
            docs.append(parse_it_act(pdf_path))
        elif "DIGITAL PERSONAL DATA PROTECTION ACT, 2023" in sample_text:
            docs.append(parse_dpdp_act(pdf_path))
    return docs
