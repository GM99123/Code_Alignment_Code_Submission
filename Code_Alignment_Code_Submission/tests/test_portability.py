"""Reproduction tests for manifest relocation, gold integrity, and rerun protection."""
import json
from pathlib import Path
import pytest
from docalign.manifest import load_manifest
from docalign.safety import sha256_file, scan_tar

ROOT = Path(__file__).resolve().parents[1]

def test_portable_manifest_and_gold_hashes():
    for case in load_manifest(ROOT / "manifest_portable.json"):
        ws = Path(case["workspace"])
        assert ws.is_dir()
        for item in case["documentation"]:
            assert sha256_file(ws / item["path"]) == item["before_sha256"]
            assert sha256_file(ROOT / "evaluator_only/gold" / case["case_id"] / Path(item["path"]).name) == item["after_sha256"]
        for cp in case["code_paths"]: assert (ws / cp).is_file()

def test_manifest_relocation(tmp_path):
    # Relative workspace paths must resolve where the manifest is moved, not where it was created.
    ws = tmp_path / "workspaces" / "case"; ws.mkdir(parents=True)
    file = tmp_path / "portable.json"; file.write_text(json.dumps([{"case_id":"case","workspace":"workspaces/case"}]))
    assert Path(load_manifest(file)[0]["workspace"]) == ws
    file.write_text(json.dumps([{"case_id":"case","workspace":"../out"}]))
    with pytest.raises(ValueError): load_manifest(file)

def test_repackaged_archives_safe():
    for arc in (ROOT / "benchmark/inputs").glob("*.tar.gz"):
        assert scan_tar(arc)["safe"]
