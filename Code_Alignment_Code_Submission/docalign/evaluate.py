"""Evaluator-only scoring. Reads gold from an evaluator directory that the agent never sees."""
from __future__ import annotations
import difflib, json, re
from pathlib import Path
from .safety import safe_rel

def _norm_lines(text: str) -> list[str]:
    return [l.rstrip() for l in text.splitlines()]

def changed_lines(original: str, updated: str) -> list[str]:
    a, b = _norm_lines(original), _norm_lines(updated)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    out = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op in ("insert", "replace"):
            out.extend(x.strip() for x in b[j1:j2] if x.strip())
    return out

def prf(pred: set, true: set) -> tuple[float, float, float]:
    tp = len(pred & true)
    p = tp / len(pred) if pred else (1.0 if not true else 0.0)
    r = tp / len(true) if true else 1.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    return round(p, 4), round(r, 4), round(f, 4)

_WORD = re.compile(r"[A-Za-z0-9_`\-\.]+")
def token_f1(pred_lines: list[str], gold_lines: list[str]) -> float:
    """Bag-of-words F1 over inserted/replaced lines: softer than exact-line match, still automatic."""
    import collections
    pc = collections.Counter(w.lower() for l in pred_lines for w in _WORD.findall(l))
    gc = collections.Counter(w.lower() for l in gold_lines for w in _WORD.findall(l))
    if not pc or not gc:
        return 0.0
    tp = sum((pc & gc).values()); p = tp / sum(pc.values()); r = tp / sum(gc.values())
    return round(2 * p * r / (p + r), 4) if p + r else 0.0

def evaluate_run(case: dict, run: dict, gold_dir: Path, workspace: Path) -> dict:
    """case: portable manifest record; run: run.json produced by the protocol; gold_dir: evaluator-only."""
    gold_paths = set(case["gold_doc_paths"])
    edited = {}
    for p in run.get("final_documents", []) or []:
        if isinstance(p, dict) and isinstance(p.get("path"), str) and isinstance(p.get("content"), str) and safe_rel(p["path"]):
            edited[p["path"]] = p["content"]
    # only count documents whose content actually changed vs the pre-change workspace copy
    changed_docs = {}
    for rel, content in edited.items():
        orig_file = workspace / rel
        orig = orig_file.read_text(encoding="utf-8", errors="replace") if orig_file.exists() else ""
        if content.rstrip() != orig.rstrip():
            changed_docs[rel] = (orig, content)
    fp, fr, ff = prf(set(changed_docs), gold_paths)
    exact = []; pred_new, gold_new = [], []; pred_set, gold_set = set(), set()
    for rel in gold_paths:
        orig = (workspace / rel).read_text(encoding="utf-8", errors="replace")
        gold_file = gold_dir / case["case_id"] / Path(rel).name
        gold = gold_file.read_text(encoding="utf-8", errors="replace")
        pred = changed_docs.get(rel, (orig, orig))[1]
        exact.append(pred.rstrip() == gold.rstrip())
        g = changed_lines(orig, gold); p = changed_lines(orig, pred)
        gold_new += g; pred_new += p
        gold_set |= {(rel, x) for x in g}; pred_set |= {(rel, x) for x in p}
    cp, cr, cf = prf(pred_set, gold_set)
    # lines inserted into NON-gold documents are collateral edits
    collateral = sum(len(changed_lines(o, c)) for rel, (o, c) in changed_docs.items() if rel not in gold_paths)
    return {"case_id": case["case_id"], "repo": case["repo"], "strategy": run["strategy"], "repetition": run.get("repetition"),
            "status": run.get("status"), "gold_doc_in_context": run.get("gold_doc_in_context"),
            "gold_doc_context_truncated": run.get("gold_doc_context_truncated"),
            "n_docs_edited": len(changed_docs), "edited_paths": sorted(changed_docs),
            "file_precision": fp, "file_recall": fr, "file_f1": ff,
            "exact_gold_match": float(sum(exact) / len(exact)) if exact else None,
            "changed_line_precision": cp, "changed_line_recall": cr, "changed_line_f1": cf,
            "changed_line_token_f1": token_f1(pred_new, gold_new), "collateral_changed_lines": collateral,
            "estimated_context_tokens": run.get("estimated_context_tokens"),
            "model_prompt_tokens": run.get("model_prompt_tokens"), "model_completion_tokens": run.get("model_completion_tokens"),
            "model_calls": run.get("model_calls"), "agent_steps": run.get("agent_steps"), "runtime_seconds": run.get("runtime_seconds"),
            "docctl_edit_attempts": run.get("docctl_edit_attempts"), "docctl_edit_failures": run.get("docctl_edit_failures"),
            "human_factual_score": None, "human_review_status": "NOT_REVIEWED"}
