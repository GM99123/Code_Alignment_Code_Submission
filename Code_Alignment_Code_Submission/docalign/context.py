"""Three deterministic context-selection strategies with full ranked traces.

Design (frozen before any held-out model run; see EXPERIMENT_PROTOCOL.md):
  * Changed-code files are always included first as BOUNDED EXCERPTS (per-file cap and a total cap
    of CODE_SHARE of the budget), identically for every strategy, so that the remaining budget is
    available for candidate documentation.
  * The RANKED candidate pool is the set of documentation files (.md/.rst/.mdx/.adoc + doc-ish .txt);
    the task is to locate affected documentation, and the changed code is already given.
  * baseline   : documentation files in deterministic path order (no relevance model).
  * lexical    : BM25 (k1=1.2, b=0.75; length-normalised) over documentation files with a query built
                 from changed-code tokens weighted by rarity. No target/gold information is used.
  * dependency : lexical + structural cues from the changed Python code: exact identifier and string-
                 literal hits (option names such as '--venv', config keys), module/command names from
                 changed file stems, imported module names, and directory proximity. Non-Python code
                 contributes only path cues (partial structural evidence, not a dependency graph).
All strategies share the same budget accounting; every candidate gets a rank, score and selection status.
"""
from __future__ import annotations
import ast, collections, math, re
from pathlib import Path
from .safety import is_code, is_doc, tokens, estimated_tokens

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "dist", "build", "__pycache__", ".tox", ".mypy_cache", ".github"}
MAX_FILE_BYTES = 400_000
CODE_SHARE = 0.40          # at most 40 % of the budget for changed-code excerpts
CODE_PER_FILE_SHARE = 0.20 # and at most 20 % per changed file
QUERY_TERMS = 80
STOP = {"the", "and", "for", "this", "with", "from", "return", "self", "that", "import", "none", "false", "true",
        "class", "def", "docs", "doc", "not", "are", "all", "any", "use", "used", "using", "can", "will", "which", "when",
        "where", "into", "than", "then", "also", "each", "only", "more", "most", "other", "some", "such", "test", "tests",
        "type", "types", "value", "values", "name", "names", "file", "files", "default", "example", "https", "http", "com",
        "org", "www", "github", "args", "kwargs", "param", "params", "str", "int", "bool", "list", "dict", "set", "get",
        "assert", "raise", "except", "try", "else", "elif", "while", "pass", "lambda", "yield", "await", "async", "with",
        "typing", "optional", "union", "callable", "iterable", "iterator", "sequence", "object", "data", "result", "results",
        "error", "errors", "new", "old", "add", "added", "remove", "removed", "update", "updated", "version", "support",
        "supported", "arg", "function", "method", "module", "package", "path", "paths", "key", "keys", "item", "items"}
STRATEGIES = ("baseline", "lexical", "dependency")

def repository_files(root: Path) -> dict[str, str]:
    result = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.is_symlink():
            continue
        rel = p.relative_to(root).as_posix()
        if SKIP_DIRS.intersection(Path(rel).parts):
            continue
        if not (is_code(rel) or is_doc(rel)) or p.stat().st_size > MAX_FILE_BYTES:
            continue
        try:
            result[rel] = p.read_text(encoding="utf-8")
        except UnicodeError:
            continue
    return result

def python_identifiers(code: str) -> set[str]:
    names: set[str] = set()
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return names
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
            if hasattr(node, "args"):
                for a in node.args.args + node.args.kwonlyargs:
                    names.add(a.arg)
        elif isinstance(node, ast.keyword) and node.arg:
            names.add(node.arg)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and 3 <= len(node.value) <= 40 and re.fullmatch(r"[-A-Za-z0-9_./ ]+", node.value):
            names.add(node.value)
    return {n for n in names if len(n) >= 3 and not n.startswith("__") and n.lower() not in STOP}

def python_imports(code: str) -> set[str]:
    mods: set[str] = set()
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return mods
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    return mods

def _bm25(query: collections.Counter, doc_tf: collections.Counter, doc_len: int, avg_len: float, df: collections.Counter, n: int, k1=1.2, b=0.75) -> float:
    s = 0.0
    for t, qw in query.items():
        tf = doc_tf.get(t, 0)
        if not tf:
            continue
        idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
        s += qw * idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * doc_len / max(avg_len, 1)))
    return s

def rank_files(files: dict[str, str], changed_code: list[str], strategy: str) -> list[dict]:
    """Rank the DOCUMENTATION candidate pool. Returns [{path, rank, score, components}] (deterministic)."""
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown strategy {strategy}")
    changed = [p for p in changed_code if p in files]
    docs = sorted(p for p in files if is_doc(p) and p not in changed)
    if strategy == "baseline":
        return [{"path": p, "rank": i + 1, "score": 0.0, "components": {"order": "path"}} for i, p in enumerate(docs)]
    # corpus statistics over documentation files
    doc_tf: dict[str, collections.Counter] = {}
    df: collections.Counter = collections.Counter()
    for p in docs:
        tf = collections.Counter(tokens(p + " " + files[p]))
        doc_tf[p] = tf; df.update(tf.keys())
    n = max(1, len(docs)); avg_len = sum(sum(tf.values()) for tf in doc_tf.values()) / n
    # query from changed code: term frequency x rarity, top QUERY_TERMS terms
    raw: collections.Counter = collections.Counter()
    for p in changed:
        for t in tokens(p):
            raw[t] += 3
        for t in tokens(files[p]):
            raw[t] += 1
    cand = {t: c * math.log(1 + n / (1 + df[t])) for t, c in raw.items() if len(t) >= 3 and t not in STOP and df[t] > 0}
    top = sorted(cand.items(), key=lambda kv: (-kv[1], kv[0]))[:QUERY_TERMS]
    query = collections.Counter({t: 1.0 + math.log(1 + raw[t]) for t, _ in top})
    idents: set[str] = set(); imports: set[str] = set(); seed_dirs: set[str] = set(); stems: set[str] = set()
    if strategy == "dependency":
        for p in changed:
            if p.endswith((".py", ".pyx")):
                idents |= python_identifiers(files[p]); imports |= python_imports(files[p])
            seed_dirs.add(Path(p).parent.as_posix())
            st = Path(p).stem.lower()
            for prefix in ("test_", "tests_"):
                if st.startswith(prefix):
                    st = st[len(prefix):]
            if len(st) >= 4 and st not in STOP:
                stems.add(st)
        module_tokens = {w for m in imports for w in tokens(m)} - STOP
    trace = []
    for p in docs:
        tf = doc_tf[p]; L = sum(tf.values()); comp = {}
        lex = _bm25(query, tf, L, avg_len, df, n)
        comp["bm25"] = round(lex, 4); comp["matched_query_terms"] = sum(1 for t in query if tf.get(t))
        score = lex
        if strategy == "dependency":
            text = files[p]; low = text.lower()
            exact = sorted(i for i in idents if i in text)
            comp["identifier_exact_hits"] = len(exact); comp["identifier_examples"] = exact[:6]
            score += 2.0 * math.log(1 + len(exact)) * 3.0            # diminishing returns, length independent
            stem_text = sum(1 for st in stems if st in low); stem_path = sum(1 for st in stems if st in p.lower())
            comp["module_name_in_text"] = stem_text; comp["module_name_in_path"] = stem_path
            score += 3.0 * stem_text + 6.0 * stem_path
            mod = len(module_tokens & set(tf)); comp["import_module_overlap"] = mod; score += 1.0 * mod
            near = any(p.startswith(d + "/") for d in seed_dirs if d not in (".", "")); comp["same_directory"] = near; score += 4.0 if near else 0.0
        trace.append({"path": p, "score": round(score, 4), "components": comp})
    trace.sort(key=lambda r: (-r["score"], r["path"]))
    for i, r in enumerate(trace):
        r["rank"] = i + 1
    return trace

def _excerpt(text: str, max_tokens: int) -> tuple[str, bool]:
    if estimated_tokens(text) <= max_tokens:
        return text, False
    return text[: max(0, max_tokens * 4 - 40)], True

def select_context(workspace: Path, changed_code: list[str], strategy: str, budget: int) -> dict:
    """Changed-code excerpts (bounded) + ranked documentation until the budget is filled."""
    if budget < 500:
        raise ValueError("budget must be >= 500 estimated tokens")
    files = repository_files(workspace)
    changed = [p for p in changed_code if p in files]
    blocks, selected, consumed = [], [], 0
    code_cap_total = int(budget * CODE_SHARE); code_cap_each = int(budget * CODE_PER_FILE_SHARE)
    for p in changed:
        remaining = code_cap_total - consumed
        if remaining < 100:
            selected.append({"path": p, "rank": 0, "estimated_tokens": 0, "truncated": True, "is_doc": False, "role": "changed_code", "selection": "skipped_code_cap"}); continue
        body, trunc = _excerpt(files[p], min(code_cap_each, remaining) - 20)
        block = f"\n===== CHANGED CODE: {p}{' [EXCERPT]' if trunc else ''} =====\n{body}\n===== END FILE =====\n"
        size = estimated_tokens(block); blocks.append(block); consumed += size
        selected.append({"path": p, "rank": 0, "estimated_tokens": size, "truncated": trunc, "is_doc": False, "role": "changed_code", "selection": "selected"})
    trace = rank_files(files, changed, strategy)
    for r in trace:
        p = r["path"]
        block = f"\n===== FILE: {p} =====\n{files[p]}\n===== END FILE =====\n"
        size = estimated_tokens(block); remaining = budget - consumed
        if remaining < 80:
            r["selection"] = "skipped_budget_exhausted"; continue
        truncated = False
        if size > remaining:
            approx = max(0, remaining * 4 - 160)
            if approx < 600:
                r["selection"] = "skipped_too_large"; continue
            block = f"\n===== FILE: {p} [TRUNCATED] =====\n{files[p][:approx]}\n===== END FILE =====\n"; size = estimated_tokens(block); truncated = True
        blocks.append(block); consumed += size
        r["selection"] = "truncated" if truncated else "selected"
        selected.append({"path": p, "rank": r["rank"], "estimated_tokens": size, "truncated": truncated, "is_doc": True, "role": "candidate_doc", "selection": r["selection"]})
    for r in trace:
        r.setdefault("selection", "not_reached")
    return {"strategy": strategy, "budget_estimated_tokens": budget, "context_estimated_tokens": consumed, "candidate_files": len(trace),
            "changed_code_included": [s for s in selected if s["role"] == "changed_code"], "selected_files": selected, "trace": trace, "context": "".join(blocks)}
