#!/usr/bin/env python3
"""Code Understanding and Documentation Alignment Agent — final research CLI.

Standalone entry point for the `docalign` package (same directory). Sub-commands:
  restore         safely restore benchmark input archives into disposable workspaces (portable manifest)
  audit           structural audit + interface-level isolation probes -> BENCHMARK_AUDIT.json
  select          dry-run the three context strategies for every case (ranked traces, no model)
  smoke           end-to-end run with mini-SWE-agent's DeterministicModel (no LLM) to test the harness
  run-protocol    frozen cases x strategies x repetitions with a real model (Ollama/LiteLLM name)
  evaluate        evaluator-only scoring of a protocol folder against gold -> run_level.csv
  stats           summary.csv, per-case tables, paired case-bootstrap comparisons
  preflight       environment report (no secrets)
Legacy stages (collect/clone/mine/review) remain in source/Code_Alignment_Research_Agent.py (unchanged, archived).
"""
from __future__ import annotations
import argparse, json, os, shutil, sys, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from docalign.restore import restore_benchmark
from docalign.audit import structural_audit, isolation_probe
from docalign.context import select_context, STRATEGIES
from docalign.manifest import load_manifest
from docalign.protocol import run_protocol, evaluate_protocol
from docalign.stats import summarize, paired_difference, case_means

def cmd_preflight(a):
    info = {"python": sys.version.split()[0], "git": bool(shutil.which("git")), "docker": bool(shutil.which("docker")), "ollama_cli": bool(shutil.which("ollama"))}
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3) as r:
            info["ollama_models"] = [m["name"] for m in json.load(r).get("models", [])]
    except Exception as e:
        info["ollama_models"] = f"unreachable ({type(e).__name__})"
    try:
        import minisweagent; info["mini_swe_agent"] = minisweagent.__version__
    except Exception: info["mini_swe_agent"] = None
    info["provider_keys_present"] = [k for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY") if os.environ.get(k)]
    info["note"] = "Availability of a model does not demonstrate a successful run; see results/."
    print(json.dumps(info, indent=1))

def cmd_restore(a):
    r = restore_benchmark(Path(a.manifest), Path(a.inputs), Path(a.workspaces), force=a.force)
    print(json.dumps({"manifest_portable": r["manifest"], "cases": [(c["case_id"], c["files_restored"], c["doc_before_matches_manifest"]) for c in r["cases"]]}, indent=1))

def cmd_audit(a):
    # Audit accepts the original/repackaged archive manifest, which has no workspace field.
    manifest = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    gold = Path(a.gold) if a.gold else None
    rows = structural_audit(manifest, Path(a.inputs), Path(a.workspaces), gold)
    iso = isolation_probe(Path(a.workspaces), gold) if gold else {"ISOLATION": "NOT_RUN (no gold dir given)"}
    out = {"generated_utc": __import__("datetime").datetime.utcnow().isoformat() + "Z", "structural": rows, "isolation": iso,
           "overall": {"STRUCTURAL": "PASS" if all(r["STRUCTURAL"] == "PASS" for r in rows) else "FAIL", "ISOLATION": iso["ISOLATION"]}}
    Path(a.out).write_text(json.dumps(out, indent=1)); print(json.dumps(out["overall"], indent=1)); print("written", a.out)

def cmd_select(a):
    manifest = load_manifest(Path(a.manifest)); report = []
    for c in manifest:
        for s in STRATEGIES:
            sel = select_context(Path(c["workspace"]), c["code_paths"], s, a.budget)
            gold = c["gold_doc_paths"][0]
            rank = next((r["rank"] for r in sel["trace"] if r["path"] == gold), None)
            inctx = any(f["path"] == gold for f in sel["selected_files"])
            report.append({"case_id": c["case_id"], "strategy": s, "candidate_files": sel["candidate_files"], "selected": len(sel["selected_files"]),
                           "estimated_tokens": sel["context_estimated_tokens"], "gold_doc_rank": rank, "gold_doc_in_context": inctx,
                           "gold_doc_truncated": next((f["truncated"] for f in sel["selected_files"] if f["path"] == gold), None),
                           "top5": [r["path"] for r in sel["trace"][:5]]})
    Path(a.out).write_text(json.dumps(report, indent=1)); 
    for r in report: print(f"{r['case_id']:40s} {r['strategy']:10s} gold_rank={r['gold_doc_rank']} in_ctx={r['gold_doc_in_context']} trunc={r['gold_doc_truncated']} sel={r['selected']}/{r['candidate_files']} tok={r['estimated_tokens']}")

def _common_run(a, deterministic=None, label="heldout"):
    return run_protocol(Path(a.manifest), Path(a.out), Path(a.gold), model_name=a.model, budget=a.budget, temperature=a.temperature, max_tokens=a.max_tokens,
                        step_limit=a.step_limit, wall_time_limit=a.wall_time_limit, repetitions=a.repetitions, api_base=a.api_base, cases=a.cases,
                        strategies=a.strategies, deterministic_outputs=deterministic, label=label)

def cmd_smoke(a):
    outputs = ["Reading evidence.\n```mswea_bash_command\ndocctl evidence 1\n```", "Listing files.\n```mswea_bash_command\ndocctl files\n```",
               "Submitting without edits.\n```mswea_bash_command\ndocctl submit 'deterministic smoke test: no edit'\n```", "Done.\n```mswea_bash_command\necho COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\n```"]
    a.model = "deterministic-smoke"; a.repetitions = 1
    rows = _common_run(a, deterministic=outputs, label="smoke")
    ev = evaluate_protocol(Path(a.manifest), Path(a.out), Path(a.gold)); print(f"smoke: {len(rows)} runs, {sum(r['status']=='ok' for r in rows)} submitted; evaluated {len(ev)}")

def cmd_run(a):
    rows = _common_run(a, label=a.label); print(f"{len(rows)} runs recorded in {a.out}")

def cmd_evaluate(a):
    ev = evaluate_protocol(Path(a.manifest), Path(a.out), Path(a.gold)); print(f"evaluated {len(ev)} runs -> {Path(a.out)/'run_level.csv'}")

def cmd_stats(a):
    import csv
    rows = json.loads((Path(a.out) / "run_level.json").read_text())
    metrics = ["file_f1", "file_precision", "file_recall", "exact_gold_match", "changed_line_f1", "changed_line_token_f1", "collateral_changed_lines", "estimated_context_tokens", "model_prompt_tokens", "model_completion_tokens", "runtime_seconds", "agent_steps", "docctl_edit_failures"]
    summ = summarize(rows, metrics)
    with (Path(a.out) / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0])); w.writeheader(); w.writerows(summ)
    pairs = {}
    for m in ("file_f1", "changed_line_f1", "changed_line_token_f1", "exact_gold_match", "model_prompt_tokens", "runtime_seconds"):
        pairs[m] = {f"{x}_vs_{y}": paired_difference(rows, m, x, y) for x, y in (("lexical", "baseline"), ("dependency", "baseline"), ("dependency", "lexical"))}
    per_case = {m: case_means(rows, m) for m in ("file_f1", "changed_line_f1", "changed_line_token_f1")}
    (Path(a.out) / "stats.json").write_text(json.dumps({"summary": summ, "paired": pairs, "per_case_means": per_case}, indent=1))
    print(json.dumps(summ, indent=1))

def main():
    p = argparse.ArgumentParser(prog="doc-align-final", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("preflight"); s.set_defaults(fn=cmd_preflight)
    s = sub.add_parser("restore"); s.add_argument("--manifest", required=True); s.add_argument("--inputs", required=True); s.add_argument("--workspaces", required=True); s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_restore)
    s = sub.add_parser("audit"); s.add_argument("--manifest", required=True); s.add_argument("--inputs", required=True); s.add_argument("--workspaces", required=True); s.add_argument("--gold"); s.add_argument("--out", default="BENCHMARK_AUDIT.json"); s.set_defaults(fn=cmd_audit)
    s = sub.add_parser("select"); s.add_argument("--manifest", required=True); s.add_argument("--budget", type=int, default=6000); s.add_argument("--out", default="results/selection_dry_run.json"); s.set_defaults(fn=cmd_select)
    for name, fn in (("smoke", cmd_smoke), ("run-protocol", cmd_run)):
        s = sub.add_parser(name); s.add_argument("--manifest", required=True); s.add_argument("--gold", required=True); s.add_argument("--out", required=True)
        s.add_argument("--model", default="ollama/qwen2.5-coder:7b"); s.add_argument("--api-base", default=None); s.add_argument("--budget", type=int, default=6000)
        s.add_argument("--temperature", type=float, default=0.0); s.add_argument("--max-tokens", type=int, default=700); s.add_argument("--step-limit", type=int, default=14)
        s.add_argument("--wall-time-limit", type=int, default=900); s.add_argument("--repetitions", type=int, default=3); s.add_argument("--cases", nargs="*"); s.add_argument("--strategies", nargs="*"); s.add_argument("--label", default="heldout"); s.set_defaults(fn=fn)
    s = sub.add_parser("evaluate"); s.add_argument("--manifest", required=True); s.add_argument("--gold", required=True); s.add_argument("--out", required=True); s.set_defaults(fn=cmd_evaluate)
    s = sub.add_parser("stats"); s.add_argument("--out", required=True); s.set_defaults(fn=cmd_stats)
    a = p.parse_args(); a.fn(a)

if __name__ == "__main__":
    main()
