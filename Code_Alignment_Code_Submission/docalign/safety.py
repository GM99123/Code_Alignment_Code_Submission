"""Path and archive safety primitives (no shell, no symlink following)."""
from __future__ import annotations
import hashlib, re, tarfile
from pathlib import Path, PureWindowsPath

MAX_MEMBER_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 200 * 1024 * 1024
MAX_MEMBERS = 20000

def safe_rel(path: str) -> bool:
    """Accept only repo-relative POSIX paths without traversal, NUL, backslash or absolute roots."""
    if not isinstance(path, str) or not path or "\x00" in path or "\\" in path or path.startswith("/"):
        return False
    p = Path(path)
    if p.is_absolute() or PureWindowsPath(path).is_absolute():
        return False
    parts = p.parts
    return bool(parts) and ".." not in parts and "." not in parts[:-1] and path not in {".", ".."}

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def scan_tar(archive: Path) -> dict:
    """Inspect a tar archive WITHOUT extracting. Returns a report with safety verdicts."""
    report = {"archive": str(archive), "members": 0, "total_bytes": 0, "unsafe_paths": [], "links": [],
              "special": [], "git_dirs": [], "oversized": [], "top_level": set()}
    with tarfile.open(archive) as tf:
        for m in tf:
            report["members"] += 1
            report["total_bytes"] += m.size
            name = m.name
            report["top_level"].add(name.split("/")[0])
            if not safe_rel(name):
                report["unsafe_paths"].append(name)
            if m.issym() or m.islnk():
                report["links"].append((name, m.linkname))
            if not (m.isfile() or m.isdir()):
                report["special"].append(name)
            if ".git" in Path(name).parts:
                report["git_dirs"].append(name)
            if m.size > MAX_MEMBER_BYTES:
                report["oversized"].append((name, m.size))
            if report["members"] > MAX_MEMBERS:
                report["unsafe_paths"].append("TOO MANY MEMBERS"); break
    report["top_level"] = sorted(report["top_level"])
    report["safe"] = not (report["unsafe_paths"] or report["links"] or report["special"] or report["git_dirs"]
                          or report["oversized"] or report["total_bytes"] > MAX_TOTAL_BYTES)
    return report

def safe_extract(archive: Path, dest: Path, strip_top: str | None = "workspace") -> int:
    """Extract only regular files with validated relative paths. Never extracts links/devices.
    Returns the number of files written. Refuses to run if scan_tar() says unsafe."""
    rep = scan_tar(archive)
    if not rep["safe"]:
        raise ValueError(f"Refusing to extract unsafe archive {archive.name}: {rep}")
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    with tarfile.open(archive) as tf:
        for m in tf:
            if not m.isfile():
                continue
            name = m.name
            if strip_top and name.startswith(strip_top + "/"):
                name = name[len(strip_top) + 1:]
            if not safe_rel(name):
                raise ValueError(f"unsafe member path {m.name}")
            out = (dest / name)
            if dest not in out.resolve().parents and out.resolve() != dest:
                raise ValueError(f"path escape {m.name}")
            out.parent.mkdir(parents=True, exist_ok=True)
            f = tf.extractfile(m)
            if f is None:
                continue
            out.write_bytes(f.read())
            n += 1
    return n

def is_doc(path: str) -> bool:
    p = path.lower()
    return p.endswith((".md", ".rst", ".adoc", ".mdx")) or (p.endswith(".txt") and ("doc" in p or "readme" in p))

def is_code(path: str) -> bool:
    return path.lower().endswith((".py", ".pyx", ".js", ".ts", ".tsx", ".jsx", ".go", ".java", ".rs", ".rb"))

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{1,}")
def tokens(s: str) -> list[str]:
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    return _TOKEN_RE.findall(s.lower())

def estimated_tokens(s: str) -> int:
    """UTF-8 bytes / 4. A BUDGET PROXY ONLY, never billable usage."""
    return max(1, len(s.encode("utf-8")) // 4)
