"""Evidence-only sandbox and the restricted `docctl` interface.

Design (frozen for the experiment):
  * The agent's working directory contains ONLY: evidence.txt (the strategy-selected context),
    documentation copies of the documentation files that appear in that evidence (editable), TASK.txt.
    Nothing else from the repository, no .git, no gold, no benchmark metadata.
  * The only commands the agent can execute are `docctl ...` sub-commands implemented in Python;
    no shell, no subprocess, no network. Everything else returns BLOCKED.
  * Edits are allowed only to the documentation copies, by exact-text replacement or line-range
    replacement with multi-line payloads (the fix for the earlier single-line limitation).
"""
from __future__ import annotations
import json, re, shlex, shutil
from pathlib import Path
from .safety import safe_rel, is_doc

HELP = """docctl commands (the ONLY commands available):
  docctl evidence [PAGE]           show the selected code/documentation evidence (pages of ~120 lines)
  docctl files                     list the editable documentation files
  docctl lines FILE START END      show numbered lines START..END of an editable documentation file (max 60)
  docctl search FILE TERM          search an editable documentation file for TERM (case-insensitive)
  docctl grep TERM                 search the evidence for TERM
  docctl replace FILE 'OLD' 'NEW'  replace ONE exact occurrence of OLD with NEW (use \\n for newlines)
  docctl replace_lines FILE START END 'NEW TEXT'   replace lines START..END with NEW TEXT (\\n for newlines)
  docctl insert_after FILE LINE 'NEW TEXT'          insert NEW TEXT after line LINE (\\n for newlines)
  docctl diff                      show your edits so far
  docctl submit 'RATIONALE'        finish; cite the code evidence that justifies the edit
Quote arguments with single quotes; write newlines as \\n inside the quotes."""

PAGE_LINES = 120

class DocCtl:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.evidence = self.root / "evidence.txt"
        self.docs_dir = self.root / "docs_editable"
        self.orig_dir = self.root / ".originals"   # read by docctl diff only
        self.log: list[dict] = []
        self.edit_attempts = 0; self.edit_failures = 0; self.submitted = False; self.rationale = ""

    # ---- helpers
    def _doc(self, rel: str) -> Path:
        if not safe_rel(rel) or not is_doc(rel):
            raise ValueError("not an editable documentation path")
        p = (self.docs_dir / rel)
        if self.docs_dir not in p.resolve().parents or p.is_symlink() or not p.is_file():
            raise ValueError("file is not in the editable set")
        return p

    @staticmethod
    def _unescape(s: str) -> str:
        return s.replace("\\n", "\n").replace("\\t", "\t")

    def editable_files(self) -> list[str]:
        return sorted(p.relative_to(self.docs_dir).as_posix() for p in self.docs_dir.rglob("*") if p.is_file())

    # ---- command dispatcher (returns (output, returncode))
    def run(self, command: str) -> tuple[str, int]:
        cmd = command.strip()
        self.log.append({"command": cmd[:2000]})
        # loop guard: the same command failing three times in a row is almost certainly a stuck agent
        recent = [e for e in self.log[:-1] if e.get("command") == cmd]
        if len(recent) >= 2 and not cmd.startswith("docctl evidence"):
            self.log[-1]["rc"] = 1
            return ("ERROR: this exact command has already been issued three times. Do something different: read the file with "
                    "`docctl lines FILE START END`, then use `docctl replace_lines` or `docctl insert_after` with line numbers, "
                    "or finish with `docctl submit 'rationale'`."), 1
        if cmd == "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT":
            self.submitted = True
            return "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\n", 0
        try:
            parts = shlex.split(cmd)
        except ValueError as e:
            return f"BLOCKED: invalid quoting ({e}). {HELP}", 126
        if not parts or parts[0] != "docctl":
            self.log[-1]["rc"] = 126
            return f"BLOCKED: only docctl commands are available.\n{HELP}", 126
        try:
            out, rc = self._dispatch(parts[1:])
        except (OSError, ValueError, IndexError) as e:
            out, rc = f"ERROR: {e}\n{HELP}", 1
        self.log[-1]["rc"] = rc
        return out, rc

    def _dispatch(self, a: list[str]) -> tuple[str, int]:
        if not a or a[0] == "help":
            return HELP, 0
        op = a[0]
        if op == "evidence":
            page = int(a[1]) if len(a) > 1 else 1
            lines = self.evidence.read_text(encoding="utf-8", errors="replace").splitlines()
            n_pages = max(1, (len(lines) + PAGE_LINES - 1) // PAGE_LINES)
            if not (1 <= page <= n_pages):
                return f"ERROR: page must be 1..{n_pages}", 1
            chunk = lines[(page - 1) * PAGE_LINES: page * PAGE_LINES]
            return f"[evidence page {page}/{n_pages}]\n" + "\n".join(chunk), 0
        if op == "files":
            return "\n".join(self.editable_files()) or "(none)", 0
        if op == "grep":
            term = a[1].lower()
            hits = [f"{i}: {l[:300]}" for i, l in enumerate(self.evidence.read_text(encoding='utf-8', errors='replace').splitlines(), 1) if term in l.lower()]
            return "\n".join(hits[:40]) or "No matches", 0
        if op == "lines":
            p = self._doc(a[1]); s, e = int(a[2]), int(a[3])
            lines = p.read_text(encoding="utf-8").splitlines()
            if not (1 <= s <= e <= len(lines)):
                return f"ERROR: range must be within 1..{len(lines)}", 1
            if e - s > 59:
                return "ERROR: at most 60 lines per request", 1
            return "\n".join(f"{i}: {lines[i-1]}" for i in range(s, e + 1)), 0
        if op == "search":
            p = self._doc(a[1]); term = a[2].lower()
            hits = [f"{i}: {l[:300]}" for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if term in l.lower()]
            return "\n".join(hits[:30]) or "No matches", 0
        if op in ("replace", "replace_lines", "insert_after"):
            self.edit_attempts += 1
            p = self._doc(a[1]); text = p.read_text(encoding="utf-8")
            if op == "replace":
                old, new = self._unescape(a[2]), self._unescape(a[3])
                if len(old) < 3 or len(new) > 6000:
                    self.edit_failures += 1; return "ERROR: OLD must be >=3 chars and NEW <=6000 chars", 1
                if text.count(old) != 1:
                    self.edit_failures += 1
                    hits = [i for i, l in enumerate(text.splitlines(), 1) if old.split("\n")[0] in l][:8]
                    return (f"ERROR: OLD text occurs {text.count(old)} times (lines {hits}); it must occur exactly once. "
                            f"Either quote a longer unique passage, or use `docctl replace_lines {a[1]} START END 'NEW TEXT'` / "
                            f"`docctl insert_after {a[1]} LINE 'NEW TEXT'` with the line numbers shown by `docctl lines`."), 1
                p.write_text(text.replace(old, new, 1), encoding="utf-8")
                return "OK: replaced", 0
            lines = text.splitlines(keepends=True)
            if op == "replace_lines":
                s, e = int(a[2]), int(a[3]); new = self._unescape(a[4])
                if not (1 <= s <= e <= len(lines)) or e - s > 80:
                    self.edit_failures += 1; return f"ERROR: range must be within 1..{len(lines)} and span <=81 lines", 1
                if len(new) > 6000:
                    self.edit_failures += 1; return "ERROR: NEW TEXT too long", 1
                new_lines = [l + "\n" for l in new.split("\n")] if new else []
                lines[s - 1:e] = new_lines
                p.write_text("".join(lines), encoding="utf-8")
                return f"OK: replaced lines {s}-{e}", 0
            if op == "insert_after":
                ln = int(a[2]); new = self._unescape(a[3])
                if not (0 <= ln <= len(lines)) or len(new) > 6000:
                    self.edit_failures += 1; return f"ERROR: LINE must be within 0..{len(lines)}", 1
                lines[ln:ln] = [l + "\n" for l in new.split("\n")]
                p.write_text("".join(lines), encoding="utf-8")
                return f"OK: inserted after line {ln}", 0
        if op == "diff":
            import difflib
            out = []
            for rel in self.editable_files():
                a_ = (self.orig_dir / rel).read_text(encoding="utf-8").splitlines()
                b_ = (self.docs_dir / rel).read_text(encoding="utf-8").splitlines()
                d = list(difflib.unified_diff(a_, b_, "before/" + rel, "after/" + rel, lineterm="", n=1))
                if d: out.extend(d)
            return "\n".join(out) or "(no edits yet)", 0
        if op == "submit":
            self.rationale = a[1] if len(a) > 1 else ""
            self.submitted = True
            (self.root / "SUBMITTED.json").write_text(json.dumps({"rationale": self.rationale}), encoding="utf-8")
            return "Submission recorded. Now run: echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT", 0
        return f"ERROR: unknown docctl command {op}\n{HELP}", 1


def build_sandbox(sandbox: Path, workspace: Path, selection: dict, task_text: str) -> dict:
    """Create the evidence-only sandbox: evidence.txt + editable copies of the documentation files
    that appear in the selected evidence (the ONLY files the agent can edit)."""
    if sandbox.exists():
        shutil.rmtree(sandbox)
    (sandbox / "docs_editable").mkdir(parents=True)
    (sandbox / ".originals").mkdir()
    (sandbox / "evidence.txt").write_text(selection["context"], encoding="utf-8")
    (sandbox / "TASK.txt").write_text(task_text, encoding="utf-8")
    editable = []
    for f in selection["selected_files"]:
        if f["is_doc"]:
            rel = f["path"]
            src = workspace / rel
            if not src.is_file() or src.is_symlink():
                continue
            for d in ("docs_editable", ".originals"):
                dst = sandbox / d / rel; dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, dst)
            editable.append(rel)
    return {"sandbox": str(sandbox), "editable_docs": editable}


def collect_final_documents(sandbox: Path) -> list[dict]:
    docs_dir = sandbox / "docs_editable"
    out = []
    for p in sorted(docs_dir.rglob("*")):
        if p.is_file():
            out.append({"path": p.relative_to(docs_dir).as_posix(), "content": p.read_text(encoding="utf-8", errors="replace")})
    return out
