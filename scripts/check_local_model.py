"""Run the six handoff diagnostics sequentially; save real raw responses or errors."""
from __future__ import annotations

import json
import re
import time
import argparse
from dataclasses import replace
from pathlib import Path

from app.config import load_config
from app.db import get_connection
from app.qa import OpenAICompatibleLLM, _build_messages, _is_llm_refusal, prepare_model_answer, get_passage_catalog
from app.retrieval import load_embedder, retrieve_sections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--output", default="model-diagnostics.json")
    parser.add_argument("--ids", nargs="+", default=["IN_01", "IN_05", "IN_08", "OFF_01", "OFF_05", "UNREL_01"])
    args = parser.parse_args()
    cfg = load_config()
    if args.model:
        cfg = replace(cfg, llm=replace(cfg.llm, model=args.model))
    root = Path(__file__).resolve().parents[1]
    questions = dict(re.findall(r"- `([^`]+)`: (.+)", (root / "CALIBRATION.md").read_text()))
    output = root / "reports" / args.output
    output.parent.mkdir(exist_ok=True)
    results = []
    try:
        embedder = load_embedder(cfg.embedding.model_name)
        load_error = None
    except Exception as exc:
        embedder, load_error = None, str(exc)
    for key in args.ids:
        started = time.monotonic()
        item = dict(id=key, model=cfg.llm.model, question=questions[key], retrieved=[], raw_answers=[], rendered_answers=[], citation_checks=[], status="error")
        conn = get_connection(cfg.resolve_path(cfg.database.path))
        try:
            if load_error:
                raise RuntimeError("Embedding model unavailable: " + load_error)
            retrieval = retrieve_sections(conn, questions[key], embedder, cfg)
            item["retrieved"] = [dict(id=h.section_id, act=h.act_code, section=h.section_number) for h in retrieval.hits]
            messages, tokens, truncated = _build_messages(questions[key], retrieval.hits,
                cfg.llm.max_prompt_tokens, cfg.llm.max_section_chars, cfg.llm.extractive_answers)
            item.update(prompt_tokens=tokens, truncated=truncated,
                dpdp_schedule_in_prompt="[DPDP Act Schedule]" in messages[-1]["content"],
                retrieval_weak=retrieval.is_weak)
            item["context_sections"] = list(dict.fromkeys(p["source"] for p in get_passage_catalog(messages))) if cfg.llm.extractive_answers else [f"{h.act_code}:{h.section_number}" for h in retrieval.hits]
            if retrieval.is_weak:
                item.update(status="refused", reason="Weak retrieval; application does not call the model")
            else:
                llm = OpenAICompatibleLLM(cfg)
                for attempt in range(2):
                    draft = llm.complete(messages)
                    item["raw_answers"].append(draft)
                    if _is_llm_refusal(draft):
                        item.update(status="refused", reason="NOT_SUPPORTED")
                        break
                    rendered, check = prepare_model_answer(conn, draft, messages, retrieval.hits, extractive=cfg.llm.extractive_answers)
                    item["rendered_answers"].append(rendered)
                    item["citation_checks"].append(dict(valid=check.valid, errors=check.errors, citations=check.citations))
                    if check.valid:
                        item["status"] = "answered"
                        item.pop("reason", None)
                        item["retries_used"] = attempt
                        break
                    item.update(status="refused", reason="Citation validation failed")
                    # Keep the complete diagnostic bounded to five minutes including the single citation retry.
                    if time.monotonic() - started >= 290:
                        item.update(status="error", reason="Five-minute diagnostic budget exhausted before retry")
                        break
                    messages += [dict(role="assistant", content=draft), dict(role="user", content=
                        "Citation verification failed: " + "; ".join(check.errors) +
                        ". Retry with a JSON array of supplied passage IDs only, or reply NOT_SUPPORTED.")]
                    llm._client.timeout = max(1, 300 - (time.monotonic() - started))
        except Exception as exc:
            item["error"] = str(exc)
        finally:
            conn.close()
        item["elapsed_seconds"] = round(time.monotonic() - started, 2)
        item["expected_status"] = "answered" if key.startswith("IN_") else "refused"
        results.append(item)
        print(json.dumps(item, indent=2, ensure_ascii=True), flush=True)
        output.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
