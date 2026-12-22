import json, sys, tarfile, io
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from docalign.safety import safe_rel, scan_tar, safe_extract, tokens
from docalign.sandbox import DocCtl, build_sandbox, collect_final_documents
from docalign.context import rank_files, select_context, STRATEGIES
from docalign.evaluate import evaluate_run, changed_lines

def test_safe_rel():
    assert safe_rel("docs/a.md") and safe_rel("README.md")
    for bad in ("../x", "/etc/passwd", "a\\b", "", ".", "..", "docs/../x", "a\x00b"):
        assert not safe_rel(bad)

def _tar_with(members: dict[str, bytes], link=None) -> Path:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, data in members.items():
            ti = tarfile.TarInfo(name); ti.size = len(data); tf.addfile(ti, io.BytesIO(data))
        if link:
            ti = tarfile.TarInfo(link[0]); ti.type = tarfile.SYMTYPE; ti.linkname = link[1]; tf.addfile(ti)
    p = Path(__import__("tempfile").mkdtemp()) / "t.tar.gz"; p.write_bytes(buf.getvalue()); return p

def test_scan_and_extract_safe(tmp_path):
    arc = _tar_with({"workspace/README.md": b"hi", "workspace/src/a.py": b"x=1"})
    rep = scan_tar(arc); assert rep["safe"]
    n = safe_extract(arc, tmp_path / "ws"); assert n == 2 and (tmp_path / "ws/README.md").read_text() == "hi"

def test_scan_rejects_traversal_and_symlink(tmp_path):
    bad = _tar_with({"workspace/../../evil.md": b"x"}); assert not scan_tar(bad)["safe"]
    with pytest.raises(ValueError): safe_extract(bad, tmp_path / "ws")
    lnk = _tar_with({"workspace/README.md": b"hi"}, link=("workspace/link.md", "/etc/passwd")); assert not scan_tar(lnk)["safe"]

def _sandbox(tmp_path):
    ws = tmp_path / "ws"; (ws / "docs").mkdir(parents=True)
    (ws / "docs/guide.md").write_text("# Guide\n\nThe default timeout is 30 seconds.\n\nMore text.\n")
    (ws / "src").mkdir(); (ws / "src/app.py").write_text("DEFAULT_TIMEOUT = 60\n")
    sel = select_context(ws, ["src/app.py"], "lexical", 2000)
    sb = tmp_path / "sb"; info = build_sandbox(sb, ws, sel, "task")
    return ws, sb, info

def test_docctl_blocks_everything_but_docctl(tmp_path):
    ws, sb, info = _sandbox(tmp_path); ctl = DocCtl(sb)
    for cmd in ("ls", "cat /etc/passwd", "python -c 1", "docctl lines ../x 1 2", "docctl replace src/app.py 'a' 'b'", "docctl lines docs/guide.md 1 999"):
        out, rc = ctl.run(cmd); assert rc != 0, cmd
    assert set(info["editable_docs"]) == {"docs/guide.md"}
    assert sorted(p.name for p in sb.iterdir()) == [".originals", "TASK.txt", "docs_editable", "evidence.txt"]

def test_docctl_multiline_edits_and_diff(tmp_path):
    ws, sb, info = _sandbox(tmp_path); ctl = DocCtl(sb)
    out, rc = ctl.run("docctl replace docs/guide.md 'is 30 seconds.' 'is 60 seconds.\\nIt can be changed.'"); assert rc == 0, out
    out, rc = ctl.run("docctl insert_after docs/guide.md 1 'Intro line'"); assert rc == 0
    out, rc = ctl.run("docctl replace_lines docs/guide.md 1 1 '# Guide (v2)'"); assert rc == 0
    out, rc = ctl.run("docctl diff"); assert "+It can be changed." in out and "+# Guide (v2)" in out
    out, rc = ctl.run("docctl replace docs/guide.md 'text.' 'x'"); assert rc == 0  # unique
    out, rc = ctl.run("docctl insert_after docs/guide.md 2 'Intro line'"); assert rc == 0
    out, rc = ctl.run("docctl replace docs/guide.md 'Intro line' 'x'"); assert rc != 0 and "exactly once" in out
    assert ctl.edit_attempts == 6 and ctl.edit_failures == 1
    docs = collect_final_documents(sb); assert docs[0]["path"] == "docs/guide.md" and "60 seconds" in docs[0]["content"]

def test_strategies_deterministic_and_changed_first(tmp_path):
    ws, sb, info = _sandbox(tmp_path)
    from docalign.context import repository_files
    files = repository_files(ws)
    for s in STRATEGIES:
        t1 = rank_files(files, ["src/app.py"], s); t2 = rank_files(files, ["src/app.py"], s)
        assert [r["path"] for r in t1] == [r["path"] for r in t2] and all(r["path"].endswith(".md") for r in t1)
    sel = select_context(ws, ["src/app.py"], "dependency", 2000); assert sel["context_estimated_tokens"] <= 2000 and all("rank" in r for r in sel["trace"])
    assert sel["selected_files"][0]["role"] == "changed_code" and sel["selected_files"][0]["path"] == "src/app.py"

def test_evaluate_scores_only_changed_docs(tmp_path):
    ws, sb, info = _sandbox(tmp_path)
    gold_dir = tmp_path / "gold" / "c1"; gold_dir.mkdir(parents=True); (gold_dir / "guide.md").write_text("# Guide\n\nThe default timeout is 60 seconds.\n\nMore text.\n")
    case = {"case_id": "c1", "repo": "r", "gold_doc_paths": ["docs/guide.md"]}
    run_ok = {"strategy": "lexical", "status": "ok", "final_documents": [{"path": "docs/guide.md", "content": "# Guide\n\nThe default timeout is 60 seconds.\n\nMore text.\n"}]}
    ev = evaluate_run(case, run_ok, tmp_path / "gold", ws); assert ev["file_f1"] == 1.0 and ev["exact_gold_match"] == 1.0 and ev["changed_line_f1"] == 1.0
    run_noedit = {"strategy": "baseline", "status": "ok", "final_documents": [{"path": "docs/guide.md", "content": (ws / "docs/guide.md").read_text()}]}
    ev2 = evaluate_run(case, run_noedit, tmp_path / "gold", ws); assert ev2["file_f1"] == 0.0 and ev2["n_docs_edited"] == 0
    assert changed_lines("a\nb\n", "a\nc\nd\n") == ["c", "d"]
