"""Frozen experiment protocol: cases x strategies x repetitions, pristine sandbox per run,
order-balanced (Latin square over strategies), evaluator-only scoring after each run."""
from __future__ import annotations
import datetime, hashlib, json, os, subprocess, sys, shutil
from pathlib import Path
from .context import select_context, STRATEGIES
from .manifest import load_manifest
from .sandbox import build_sandbox, collect_final_documents
from .evaluate import evaluate_run
from .agent import TASK_TEXT, SYSTEM_TEMPLATE, INSTANCE_TEMPLATE

def frozen_settings(model_name: str, budget: int, temperature: float, max_tokens: int, step_limit: int, wall_time_limit: int, repetitions: int, api_base: str | None) -> dict:
    s = {"protocol_version": "1.0", "frozen_utc": datetime.datetime.utcnow().isoformat() + "Z", "mini_swe_agent_version": "2.4.6",
         "model_name": model_name, "api_base": api_base, "temperature": temperature, "max_tokens": max_tokens, "step_limit": step_limit,
         "wall_time_limit_seconds": wall_time_limit, "context_budget_estimated_tokens": budget, "strategies": list(STRATEGIES), "repetitions": repetitions,
         "order_balancing": "Latin square over strategies per (case, repetition); cases iterated in manifest order; repetitions outermost",
         "system_template_sha256": hashlib.sha256(SYSTEM_TEMPLATE.encode()).hexdigest(), "instance_template_sha256": hashlib.sha256(INSTANCE_TEMPLATE.encode()).hexdigest(),
         "task_text_sha256": hashlib.sha256(TASK_TEXT.encode()).hexdigest(), "evidence_visibility": "selected context only (strategy output); editable docs = documentation files inside the selected context",
         "scoring": "file P/R/F1 over documents whose content changed; exact gold match; changed-line P/R/F1; token-F1; collateral lines; usage from trajectory"}
    return s

def latin_order(index: int) -> list[str]:
    s = list(STRATEGIES); k = index % len(s)
    return s[k:] + s[:k]

def run_protocol(manifest_portable: Path, out_dir: Path, gold_dir: Path, *, model_name: str, budget: int, temperature: float, max_tokens: int,
                 step_limit: int, wall_time_limit: int, repetitions: int, api_base: str | None = None, cases: list[str] | None = None,
                 strategies: list[str] | None = None, deterministic_outputs: list[str] | None = None, label: str = "heldout") -> list[dict]:
    manifest = load_manifest(manifest_portable)
    if cases:
        manifest = [c for c in manifest if c["case_id"] in cases]
    out_dir = out_dir.resolve(); gold_dir = gold_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    settings = frozen_settings(model_name, budget, temperature, max_tokens, step_limit, wall_time_limit, repetitions, api_base)
    settings["label"] = label; settings["cases"] = [c["case_id"] for c in manifest]
    settings_path = out_dir / "frozen_settings.json"
    if settings_path.exists():
        original = json.loads(settings_path.read_text(encoding="utf-8"))
        common = set(original) & set(settings) - {"frozen_utc"}
        mismatches = [k for k in sorted(common) if original[k] != settings[k]]
        if mismatches:
            raise ValueError("Existing run directory has different protocol settings: " + ", ".join(mismatches))
    else:
        settings_path.write_text(json.dumps(settings, indent=1), encoding="utf-8")
    rows = []
    python = sys.executable
    for rep in range(1, repetitions + 1):
        for ci, case in enumerate(manifest):
            order = latin_order(ci + rep - 1)
            if strategies:
                order = [s for s in order if s in strategies]
            for strategy in order:
                run_id = f"{case['case_id']}__{strategy}__rep{rep}"
                run_dir = out_dir / "runs" / run_id
                if (run_dir / "run.json").exists():
                    rows.append(json.loads((run_dir / "run.json").read_text())); continue
                run_dir.mkdir(parents=True, exist_ok=True)
                ws = Path(case["workspace"])
                sel = select_context(ws, case["code_paths"], strategy, budget)
                (run_dir / "selection_trace.json").write_text(json.dumps({k: v for k, v in sel.items() if k != "context"}, indent=1), encoding="utf-8")
                sandbox = run_dir / "sandbox"
                sb = build_sandbox(sandbox, ws, sel, TASK_TEXT)
                gold_in = [f for f in sel["selected_files"] if f["path"] in case["gold_doc_paths"]]
                cfg = {"sandbox": str(sandbox), "model_name": model_name, "temperature": temperature, "max_tokens": max_tokens, "step_limit": step_limit,
                       "wall_time_limit": wall_time_limit, "changed_code": case["code_paths"], "editable_docs": sb["editable_docs"],
                       "trajectory_path": str(run_dir / "trajectory.json"), "result_path": str(run_dir / "agent_result.json"), "api_base": api_base,
                       "deterministic_outputs": deterministic_outputs}
                (run_dir / "agent_config.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8")
                started = datetime.datetime.utcnow().isoformat() + "Z"
                # Explicitly permit only supported provider credentials to the agent worker.
                # They are NEVER written into agent_config.json or result files.
                provider_keys = {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY"}
                env = {k: v for k, v in os.environ.items() if not any(s in k.upper() for s in ("KEY", "TOKEN", "SECRET", "PASSWORD")) or k in provider_keys}
                env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1]); env["MSWEA_SILENT_STARTUP"] = "1"; env["MSWEA_COST_TRACKING"] = "ignore_errors"
                try:
                    cp = subprocess.run([python, "-m", "docalign.agent", str(run_dir / "agent_config.json")], cwd=str(sandbox), env=env,
                                        capture_output=True, text=True, timeout=wall_time_limit + 120)
                    (run_dir / "worker_stdout.txt").write_text(cp.stdout[-200000:], encoding="utf-8"); (run_dir / "worker_stderr.txt").write_text(cp.stderr[-200000:], encoding="utf-8")
                    worker_rc = cp.returncode
                except subprocess.TimeoutExpired as e:
                    worker_rc = -9; (run_dir / "worker_stderr.txt").write_text(f"TIMEOUT {e}", encoding="utf-8")
                ended = datetime.datetime.utcnow().isoformat() + "Z"
                res_path = run_dir / "agent_result.json"
                agent_res = json.loads(res_path.read_text()) if res_path.exists() else {"exit_status": "WorkerFailure", "error": f"worker rc {worker_rc}"}
                status = "ok" if agent_res.get("exit_status") == "Submitted" else ("agent_" + str(agent_res.get("exit_status") or "error")).lower()
                final_docs = collect_final_documents(sandbox)
                run = {"run_id": run_id, "case_id": case["case_id"], "repo": case["repo"], "commit": case["commit"], "strategy": strategy, "repetition": rep,
                       "label": label, "started_utc": started, "ended_utc": ended, "worker_returncode": worker_rc, "status": status,
                       "estimated_context_tokens": sel["context_estimated_tokens"], "budget_estimated_tokens": budget, "candidate_files": sel["candidate_files"],
                       "selected_paths": [f["path"] for f in sel["selected_files"]], "editable_docs": sb["editable_docs"],
                       "gold_doc_in_context": bool(gold_in), "gold_doc_context_truncated": bool(gold_in and gold_in[0]["truncated"]),
                       "evidence_sha256": hashlib.sha256(sel["context"].encode()).hexdigest(), "model_name": model_name, "temperature": temperature,
                       **{k: agent_res.get(k) for k in ("exit_status", "error", "runtime_seconds", "model_calls", "agent_steps", "model_prompt_tokens", "model_completion_tokens", "format_errors", "docctl_edit_attempts", "docctl_edit_failures", "submitted", "rationale")},
                       "final_documents": final_docs}
                (run_dir / "run.json").write_text(json.dumps(run, indent=1), encoding="utf-8")
                rows.append(run)
                print(f"{run_id}: {status} steps={agent_res.get('agent_steps')} edits={agent_res.get('docctl_edit_attempts')} gold_in_ctx={bool(gold_in)} {agent_res.get('runtime_seconds')}s", flush=True)
    return rows

def evaluate_protocol(manifest_portable: Path, out_dir: Path, gold_dir: Path) -> list[dict]:
    import csv
    manifest = {c["case_id"]: c for c in load_manifest(manifest_portable)}
    rows = []
    for run_file in sorted((out_dir / "runs").glob("*/run.json")):
        run = json.loads(run_file.read_text(encoding="utf-8"))
        case = manifest[run["case_id"]]
        ev = evaluate_run(case, run, gold_dir, Path(case["workspace"]))
        ev.update({"run_id": run["run_id"], "commit": run["commit"], "started_utc": run["started_utc"], "ended_utc": run["ended_utc"], "model_name": run["model_name"],
                   "evidence_sha256": run["evidence_sha256"], "trajectory": str(run_file.parent / "trajectory.json"), "exit_status": run.get("exit_status"),
                   "format_errors": run.get("format_errors"), "selected_paths": "|".join(run["selected_paths"])})
        rows.append(ev)
    if rows:
        cols = list(rows[0])
        with (out_dir / "run_level.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
        (out_dir / "run_level.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return rows
