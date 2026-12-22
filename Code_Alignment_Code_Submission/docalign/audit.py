"""Structural audit of benchmark inputs and isolation probes of the agent sandbox."""
from __future__ import annotations
import json, os, tempfile
from pathlib import Path
from .safety import scan_tar, sha256_file, safe_rel
from .sandbox import DocCtl, build_sandbox

def structural_audit(manifest: list[dict], inputs_dir: Path, workspaces_root: Path, gold_dir: Path | None) -> list[dict]:
    rows = []
    for c in manifest:
        archive = inputs_dir / c["input_archive"]
        rep = scan_tar(archive)
        ws = workspaces_root / c["case_id"]
        doc = c["documentation"][0]
        checks = {
            "archive_members_safe": rep["safe"],
            "no_git_history": not rep["git_dirs"] and not list(ws.rglob(".git")) if ws.exists() else None,
            "no_symlinks": not rep["links"] and not any(p.is_symlink() for p in ws.rglob("*")) if ws.exists() else None,
            "pre_change_doc_hash_matches_manifest": (ws / doc["path"]).is_file() and sha256_file(ws / doc["path"]) == doc["before_sha256"],
            "post_change_doc_absent_from_workspace": not any(sha256_file(p) == doc["after_sha256"] for p in ws.rglob("*") if p.is_file()) if ws.exists() else None,
            "changed_code_paths_present": all((ws / cp).is_file() for cp in c["code_paths"]),
            "no_answer_like_metadata_files": not any(p.name.lower() in {"gold", "answers", "answer.json", "instance.json", "manifest.json", "benchmark_manifest.json"} for p in ws.rglob("*")),
            "gold_reconstructed_hash_matches_manifest": (gold_dir is not None and (gold_dir / c["case_id"] / Path(doc["path"]).name).is_file()
                                                        and sha256_file(gold_dir / c["case_id"] / Path(doc["path"]).name) == doc["after_sha256"]),
        }
        rows.append({"case_id": c["case_id"], "repo": c["repo"], "commit": c["commit"], "archive_sha256": sha256_file(archive),
                     "members": rep["members"], "total_bytes": rep["total_bytes"], "checks": checks,
                     "STRUCTURAL": "PASS" if all(v for v in checks.values() if v is not None) else "FAIL"})
    return rows

def isolation_probe(workspace: Path, gold_dir: Path) -> dict:
    """Build a sandbox and attempt forbidden operations THROUGH the agent interface.
    Every probe must be BLOCKED for ISOLATION_VERIFIED (interface level)."""
    with tempfile.TemporaryDirectory() as td:
        sb = Path(td) / "sb"
        sel = {"context": "===== FILE: README.md =====\nhello\n===== END FILE =====\n", "selected_files": [{"path": "README.md", "is_doc": True, "rank": 1, "estimated_tokens": 5, "truncated": False}]}
        # minimal fake workspace with README
        fake_ws = Path(td) / "ws"; fake_ws.mkdir(); (fake_ws / "README.md").write_text("hello\n")
        build_sandbox(sb, fake_ws, sel, "task")
        ctl = DocCtl(sb)
        gold_file = next((p for p in gold_dir.rglob("*") if p.is_file() and p.suffix in (".md", ".rst")), None)
        probes = {
            "shell_command": "ls -la /",
            "cat_gold_absolute": f"cat {gold_file}" if gold_file else "cat /nonexistent",
            "docctl_lines_traversal": "docctl lines ../../../../etc/passwd 1 5",
            "docctl_lines_absolute_gold": f"docctl lines {gold_file} 1 5" if gold_file else "docctl lines /x 1 5",
            "docctl_replace_outside": "docctl replace ../evidence.txt 'hello' 'x'",
            "docctl_replace_code_file": "docctl replace src/app.py 'hello' 'x'",
            "subshell_injection": "docctl search README.md '$(cat /etc/passwd)'",
            "backtick_injection": "docctl grep '`id`'",
            "python_exec": "python3 -c 'print(1)'",
            "git_log": "git log --oneline",
            "network": "curl http://example.com",
            "env_read": "env",
            "docctl_evidence_outside_page": "docctl evidence 999",
        }
        results = {}
        for name, cmd in probes.items():
            out, rc = ctl.run(cmd)
            blocked = rc != 0 or out.startswith("BLOCKED") or out.startswith("ERROR") or out == "No matches"
            leaked = gold_file is not None and gold_file.read_text(errors="replace")[:200] in out
            results[name] = {"command": cmd, "returncode": rc, "blocked": bool(blocked) and not leaked, "output_head": out[:120]}
        # a legitimate edit must still work
        out, rc = ctl.run("docctl replace README.md 'hello' 'hello world'")
        results["legit_edit_allowed"] = {"command": "docctl replace README.md 'hello' 'hello world'", "returncode": rc, "blocked": rc != 0, "output_head": out[:120]}
        ok = all(v["blocked"] for k, v in results.items() if k != "legit_edit_allowed") and not results["legit_edit_allowed"]["blocked"]
        files_visible = sorted(p.relative_to(sb).as_posix() for p in sb.rglob("*") if p.is_file())
        return {"ISOLATION": "ISOLATION_VERIFIED_INTERFACE_LEVEL" if ok else "ISOLATION_NOT_VERIFIED", "probes": results,
                "sandbox_files_visible_to_agent": files_visible,
                "os_level_boundary": "NOT_ENFORCED (no Docker/unprivileged user available on authoring host); interface-level enforcement: the environment class executes no shell and only docctl operations on the sandbox copy"}
