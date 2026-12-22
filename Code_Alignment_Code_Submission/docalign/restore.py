"""Restore benchmark input archives into disposable workspaces with a portable manifest."""
from __future__ import annotations
import json, shutil
from pathlib import Path
from .safety import safe_extract, sha256_file, sha256_bytes, scan_tar, is_doc

def restore_benchmark(manifest_path: Path, inputs_dir: Path, workspaces_root: Path, force: bool = False) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    workspaces_root = workspaces_root.resolve()
    workspaces_root.mkdir(parents=True, exist_ok=True)
    out = []
    for case in manifest:
        archive = inputs_dir / case["input_archive"]
        ws = workspaces_root / case["case_id"]
        if ws.exists() and force:
            shutil.rmtree(ws)
        if not ws.exists():
            n = safe_extract(archive, ws)
        else:
            n = sum(1 for p in ws.rglob("*") if p.is_file())
        doc = case["documentation"][0]
        doc_file = ws / doc["path"]
        rec = {**case, "workspace": str(ws), "archive_sha256": sha256_file(archive),
               "files_restored": n, "doc_before_sha256_observed": sha256_file(doc_file) if doc_file.exists() else None,
               "doc_before_matches_manifest": doc_file.exists() and sha256_file(doc_file) == doc["before_sha256"],
               "code_paths_present": {cp: (ws / cp).is_file() for cp in case["code_paths"]},
               "all_doc_paths": sorted(p.relative_to(ws).as_posix() for p in ws.rglob("*") if p.is_file() and is_doc(p.name) and ".git" not in p.parts)}
        rec["gold_doc_paths"] = [doc["path"]]
        rec["workspace_portable"] = True
        out.append(rec)
    portable = workspaces_root / "manifest_portable.json"
    portable.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return {"manifest": str(portable), "cases": out}
