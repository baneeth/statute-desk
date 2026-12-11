"""Run the bundled evaluation against a real model, preserving every draft and source."""
import argparse
import json
import time
import hashlib
from dataclasses import replace
from pathlib import Path

from app.config import load_config
from app.db import get_connection, init_db
from app.qa import OpenAICompatibleLLM, answer_question, verify_citations, prepare_model_answer, _is_llm_refusal
from app.retrieval import load_embedder


class RecordingLLM:
    def __init__(self, wrapped):
        self.wrapped = wrapped
        self.drafts = []
        self.prompts = []

    def complete(self, messages):
        self.prompts.append(messages)
        result = self.wrapped.complete(messages)
        self.drafts.append(result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--owner", default="arushi")
    parser.add_argument("--output", default="evaluation-results.json")
    parser.add_argument("--max-prompt-tokens", type=int)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    cfg = load_config()
    if args.model:
        cfg = replace(cfg, llm=replace(cfg.llm, model=args.model))
    if args.max_prompt_tokens:
        cfg = replace(cfg, llm=replace(cfg.llm, max_prompt_tokens=args.max_prompt_tokens))
    llm = RecordingLLM(OpenAICompatibleLLM(cfg))
    # Fail before starting a benchmark when the requested model has not finished downloading.
    models = llm.wrapped._client.models.list()
    if cfg.llm.model.removesuffix(":latest") not in {m.id.removesuffix(":latest") for m in models.data}:
        raise RuntimeError("Requested model is not available; no evaluation run was created.")
    embedder = load_embedder(cfg.embedding.model_name)
    conn = get_connection(cfg.resolve_path(cfg.database.path))
    init_db(conn)
    cur = conn.execute("INSERT INTO evaluation_runs(owner,status,model) VALUES (?,'running',?)", (args.owner, cfg.llm.model))
    run_id = cur.lastrowid
    conn.commit()
    results = []
    items = json.loads((root / "eval/questions.json").read_text(encoding="utf-8"))
    output = root / "reports" / args.output
    profile = dict(max_prompt_tokens=cfg.llm.max_prompt_tokens, max_section_chars=cfg.llm.max_section_chars,
        max_output_tokens=cfg.llm.max_output_tokens, embedding=cfg.embedding.model_name,
        reranker=cfg.reranker.model_name if cfg.reranker.enabled else None,
        min_dense_score=cfg.retrieval.min_dense_score, min_fused_score=cfg.retrieval.min_fused_score,
        extractive_answers=cfg.llm.extractive_answers,
        answer_mode="validated-passage-selection" if cfg.llm.extractive_answers else "legacy-generation",
        qa_sha256=hashlib.sha256((root/"app/qa.py").read_bytes()).hexdigest(),
        retrieval_sha256=hashlib.sha256((root/"app/retrieval.py").read_bytes()).hexdigest(),
        dataset_sha256=hashlib.sha256((root/"eval/questions.json").read_bytes()).hexdigest())
    evidence = root / "reports" / (output.stem + "-sources.json")
    sources = []
    started = time.monotonic()
    try:
        for item in items:
            t = time.monotonic()
            record = dict(item, model=cfg.llm.model)
            llm.drafts, llm.prompts = [], []
            try:
                response = answer_question(conn, item["question"], embedder, llm, cfg)
                actual = {c["act_code"] + ":" + c["section_number"] for c in response.citations}
                expected = set(item["expected_sections"])
                checks = []
                for draft in llm.drafts:
                    if _is_llm_refusal(draft):
                        checks.append(dict(refusal_token=True, valid=None, errors=[]))
                    else:
                        rendered, check = prepare_model_answer(conn, draft, llm.prompts[0], response.closest_sections,
                            extractive=cfg.llm.extractive_answers)
                        checks.append(dict(valid=check.valid, rendered_answer=rendered,
                            exact_source_valid=check.valid if cfg.llm.extractive_answers else None, errors=check.errors))
                record.update(status="refused" if response.refused else "answered", citations=sorted(actual), answer=response.answer_text,
                    raw_answers=llm.drafts, citation_checks=checks, retries=response.retries_used,
                    retrieval=[dict(id=h.section_id, act=h.act_code, section=h.section_number) for h in response.closest_sections],
                    max_dense_score=response.max_dense_score, max_fused_score=response.max_fused_score,
                    prompt_tokens=response.approx_prompt_tokens, truncated=response.truncated_context,
                    passed=response.refused if item["should_refuse"] else not response.refused and expected.issubset(actual))
                sources.append(dict(id=item["id"], sources=[dict(act=h.act_code, section=h.section_number, text=h.text) for h in response.closest_sections], prompts=llm.prompts))
            except Exception as exc:
                record.update(status="error", error=str(exc), passed=False, raw_answers=llm.drafts)
            record["elapsed_seconds"] = round(time.monotonic()-t, 2)
            results.append(record)
            output.write_text(json.dumps(dict(model=cfg.llm.model, profile=profile, run_id=run_id, status="running", results=results), indent=2, ensure_ascii=False), encoding="utf-8")
            evidence.write_text(json.dumps(sources, indent=2, ensure_ascii=False), encoding="utf-8")
            conn.execute("UPDATE evaluation_runs SET results_json=? WHERE id=?", (json.dumps(results), run_id))
            conn.commit()
            print(json.dumps(record, ensure_ascii=True), flush=True)
        supported = [r for r in results if not r["should_refuse"]]
        unsupported = [r for r in results if r["should_refuse"]]
        summary = dict(model=cfg.llm.model, profile=profile, run_id=run_id, status="completed", elapsed_seconds=round(time.monotonic()-started, 2),
            citation_accuracy=100*sum(r["passed"] for r in supported)/len(supported),
            correct_refusal_rate=100*sum(r["status"]=="refused" for r in unsupported)/len(unsupported),
            results=results)
        output.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        conn.execute("UPDATE evaluation_runs SET status='completed' WHERE id=?", (run_id,))
        conn.commit()
        print(json.dumps({key: value for key,value in summary.items() if key!='results'}), flush=True)
    finally:
        conn.execute("UPDATE evaluation_runs SET status='interrupted' WHERE id=? AND status='running'", (run_id,))
        conn.commit()
        conn.close()


if __name__ == "__main__":
    main()
