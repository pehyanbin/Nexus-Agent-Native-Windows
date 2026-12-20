import difflib, fnmatch, io, os, stat, zipfile
from pathlib import Path
from .storage import root, db, snapshot, uid

MAX = 4 * 1024 * 1024


def safe(pid, path, base=None):
    if (
        not path
        or "\\" in path
        or ":" in path
        or any(ord(c) < 32 for c in path)
        or Path(path).is_absolute()
        or ".." in Path(path).parts
    ):
        raise ValueError("Use a relative workspace path")
    p = base or root(pid)
    for part in Path(path).parts:
        if part.rstrip(" .") != part or part.upper().split(".")[0] in {
            "AUX",
            "NUL",
            "CON",
            "PRN",
            *[f"{k}{i}" for k in ("LPT", "COM") for i in range(10)],
        }:
            raise ValueError("Unsupported filename")
        p = p / part
        if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
            raise ValueError("Links are disabled")
        if p.exists():
            s = p.stat()
            if not stat.S_ISDIR(s.st_mode) and (
                not stat.S_ISREG(s.st_mode) or s.st_nlink != 1
            ):
                raise ValueError("Special files are disabled")
    return p


def raw(p):
    if not p.is_file() or p.stat().st_size > MAX:
        raise ValueError("Expected a file up to 4 MiB")
    return p.read_bytes()


def decode(p):
    b = raw(p)
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        doc = PdfReader(io.BytesIO(b))
        return "\n".join(
            (page.extract_text() or "")[:30000] for page in list(doc.pages)[:30]
        )[:200000]
    if p.suffix.lower() == ".docx":
        import docx

        if (
            sum(i.file_size for i in zipfile.ZipFile(io.BytesIO(b)).infolist())
            > 16000000
        ):
            raise ValueError("Document too large")
        return "\n".join(x.text for x in docx.Document(io.BytesIO(b)).paragraphs)[
            :200000
        ]
    if b"\x00" in b:
        raise ValueError("Binary file. Use download.")
    return b.decode("utf8")


def write(pid, path, b, action, create=False):
    p = safe(pid, path)
    if len(b) > MAX:
        raise ValueError("4 MiB file limit")
    if create and p.exists():
        raise ValueError("Destination already exists")
    prev = raw(p) if p.exists() else None
    tmp = p.with_name(".nexus-" + uid())
    with tmp.open("xb") as f:
        f.write(b)
    snapshot(pid, path, action, prev)
    os.replace(tmp, p)
    return dict(path=path, bytes=len(b))


def info(base, p):
    return dict(
        path=p.relative_to(base).as_posix(),
        directory=p.is_dir(),
        size=p.stat().st_size,
        modified=p.stat().st_mtime,
    )


def files(pid, op, path=".", content="", destination="", query="", old="", seq=0):
    base = root(pid)
    p = safe(pid, path)
    if op == "list_directory":
        return {
            "files": [
                info(base, safe(pid, x.relative_to(base).as_posix()))
                for x in sorted(
                    p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())
                )[:1500]
            ]
        }
    if op == "get_file_info":
        return info(base, p)
    if op == "read_file":
        return dict(
            path=path, content=decode(p), readonly=p.suffix.lower() in (".docx", ".pdf")
        )
    if op.startswith("search_"):
        hits = []
        for i, x in enumerate(p.rglob("*")):
            if i > 5000 or len(hits) >= 100:
                break
            x = safe(pid, x.relative_to(base).as_posix())
            if op == "search_files":
                if (
                    fnmatch.fnmatch(x.name.lower(), query.lower())
                    or query.lower() in x.name.lower()
                ):
                    hits.append(info(base, x))
            elif (
                x.is_file()
                and x.stat().st_size < MAX
                and x.suffix.lower() not in (".pdf", ".docx")
            ):
                try:
                    for n, line in enumerate(decode(x).splitlines(), 1):
                        if query.lower() in line.lower():
                            hits.append(
                                dict(
                                    path=x.relative_to(base).as_posix(),
                                    line=n,
                                    preview=line[:300],
                                )
                            )
                            if len(hits) >= 100:
                                break
                except (UnicodeError, ValueError):
                    pass
        return dict(matches=hits)
    if op == "create_directory":
        p.mkdir(parents=True)
        snapshot(pid, path, op)
        return dict(path=path)
    if op == "delete_file":
        snapshot(pid, path, op, raw(p))
        p.unlink()
        return dict(deleted=path)
    if op in ("move_file", "rename_file", "copy_file"):
        b = raw(p)
        result = write(pid, destination, b, op, True)
        if op != "copy_file":
            snapshot(pid, path, op, b)
            p.unlink()
        return result
    if op in ("restore_file", "generate_diff") and seq:
        row = db.execute(
            "SELECT previous FROM history WHERE project=? AND seq=? AND path=?",
            (pid, seq, path),
        ).fetchone()
        if not row or row[0] is None:
            raise ValueError("No backup for this version")
        if op == "restore_file":
            return write(pid, path, row[0], op)
        content = row[0].decode()
    if op == "generate_diff":
        before = decode(p) if p.exists() else ""
        return dict(
            before=before,
            after=content,
            diff="\n".join(
                difflib.unified_diff(
                    before.splitlines(), content.splitlines(), lineterm=""
                )
            ),
        )
    if op == "edit_file":
        before = decode(p)
        if not old or before.count(old) != 1:
            raise ValueError("Expected exactly one match")
        content = before.replace(old, content)
    elif op == "append_file":
        content = decode(p) + content
    elif op not in ("write_file", "create_file"):
        raise ValueError("Unknown operation")
    return write(pid, path, content.encode(), op, op == "create_file")
