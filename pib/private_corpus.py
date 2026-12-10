"""Local-only archival safeguards. No network or public artifact handling."""
import hashlib
import os
from pathlib import Path
import re

def select_cases(cases,ids):
    if not ids:
        return cases
    if len(set(ids))!=len(ids) or set(ids)-{c["id"] for c in cases}:
        raise ValueError("Unknown or duplicate selected candidate ID")
    return [c for c in cases if c["id"] in ids]

def reference_matches(current,previous):
    if current["id"]!=previous["id"]:
        return False
    return all(isinstance(previous.get(k),str) and
               re.fullmatch(r"[0-9a-f]{64}",previous[k]) and
               current.get(k)==previous[k] for k in ("document_sha256","text_sha256"))

def save_private(folder,case,raw,text,root):
    folder=Path(folder).resolve()
    root=Path(root).resolve()
    if folder.is_relative_to(root):
        raise ValueError("Private corpus must be outside the repository")
    if not re.fullmatch(r"H\d{3}",case["id"]) or case["format"] not in ("pdf","html"):
        raise ValueError("Invalid archive file name")
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    entries=[(folder/(case["id"]+"."+case["format"]),raw),
             (folder/(case["id"]+".txt"),text.encode("utf-8"))]
    for path,data in entries:
        if path.is_symlink() or (path.exists() and (not path.is_file() or path.read_bytes()!=data)):
            raise ValueError("Existing private corpus copy differs; preserve and review")
    for path,data in entries:
        if not path.exists():
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"wb") as handle:
                handle.write(data)
