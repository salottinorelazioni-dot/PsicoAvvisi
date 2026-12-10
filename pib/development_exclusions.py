"""Phase 6 metadata-only exclusion index. Never import or execute a probe.

Explicit development inputs only. No holdout content, no training or inference.
An exact-match index complements (does not replace) full family review.
"""
import ast
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

REGISTER_PATTERNS = (
    "adaptive-development-register-*.json",
    "smartdiscovery-development-register*.json",
    "smartdiscovery-probe-*.json",
    "smartvalidator-development-register-*.json",
    "smartvalidator-cancellation-register-*.json",
)
REPORT_PATTERNS = (
    "result-adaptive-live-*.json",
    "result-smartdiscovery-live-*.json",
    "result-smartdiscovery-probe-*.json",
    "result-smartvalidator-*.json",
)
PROBES = (
    "smartvalidator_direct_protocol_live.py",
    "smartvalidator_catalog_c04.py",
    "smartvalidator_c04_scanner.py",
    "smartvalidator_alternative_deadline_live.py",
    "smartvalidator_bilingual_deadline.py",
)
SHA_KEYS = {"sha256", "document_sha256"}
SHA = re.compile(r"[0-9a-f]{64}")
URL = re.compile(r"https?://[^\s<>\"']+")
FAKE_HOSTS = {"example.test", "example.org", "example.com", "localhost", "127.0.0.1"}

def public_literal(value):
    if not isinstance(value, str) or not URL.fullmatch(value):
        return False
    try:
        p = urlsplit(value)
        return bool(p.hostname and "." in p.hostname and p.hostname not in FAKE_HOSTS
                    and not p.hostname.endswith((".test", ".invalid", ".example"))
                    and p.path not in ("", "/") and not p.path.endswith("/")
                    and not p.username and not p.password)
    except ValueError:
        return False

def json_values(obj, key=None):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from json_values(v, k)
    elif isinstance(obj, list):
        for v in obj:
            yield from json_values(v, key)
    elif isinstance(obj, str):
        if public_literal(obj):
            yield ("url", obj)
        if key in SHA_KEYS and SHA.fullmatch(obj):
            yield ("hash", obj)

def literal(node, constants):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return constants.get(node.id)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a,b = literal(node.left,constants),literal(node.right,constants)
        if a is not None and b is not None:
            return a+b
    return None

def source_values(path):
    tree=ast.parse(path.read_text(encoding="utf-8"))
    constants={}
    for node in tree.body:
        if isinstance(node,ast.Assign):
            value=literal(node.value,constants)
            if value is not None:
                for target in node.targets:
                    if isinstance(target,ast.Name):
                        constants[target.id]=value
    for node in ast.walk(tree):
        value=literal(node,constants)
        if public_literal(value):
            yield ("url",value)
        if isinstance(node,ast.Dict):
            for k,v in zip(node.keys,node.values):
                key=literal(k,constants)
                value=literal(v,constants)
                if key in SHA_KEYS and value and SHA.fullmatch(value):
                    yield ("hash",value)

def development_metadata(root):
    folder=Path(root)/"pib"
    paths=set()
    for pattern in REGISTER_PATTERNS+REPORT_PATTERNS:
        paths.update(folder.glob(pattern))
    paths.update(folder/name for name in PROBES if (folder/name).is_file())
    values={}
    for path in sorted(paths):
        # Paths are selected by fixed development-only patterns, never by
        # candidate filenames or user-supplied arbitrary input.
        if path.suffix==".json":
            items=json_values(json.loads(path.read_text(encoding="utf-8")))
        else:
            items=source_values(path)
        for key,value in items:
            values.setdefault((key,value),set()).add(path.name)
    records=[]
    for i,((key,value),origins) in enumerate(sorted(values.items()),1):
        records.append({"id":f"post04-dev-{i:04d}","kind":key,"value":value,
                        "provenance":sorted(origins)})
    return records,sorted(p.name for p in paths)
