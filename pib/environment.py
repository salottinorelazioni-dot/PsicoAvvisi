"""Capture actual dependency and model fingerprints without contacting sources."""
import hashlib
import importlib.metadata as md
import json
import platform
import sys
from pathlib import Path
from semantic import MODEL_REVISION, MODEL_FILES, REVIEW_MARGIN

def main(folder):
    files={}
    for name,(_,expected,_) in MODEL_FILES.items():
        path=folder/name
        with path.open("rb") as stream:
            actual=hashlib.file_digest(stream,"sha256").hexdigest()
        if actual!=expected:
            raise RuntimeError("Model checksum mismatch: "+name)
        files[name]={"sha256":actual,"bytes":path.stat().st_size}
    import onnxruntime as rt
    cpu=""
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu=line.split(":",1)[1].strip()
                break
    except OSError:
        pass
    print(json.dumps({"python":sys.version,"platform":platform.platform(),"cpu":cpu,
      "providers":rt.get_available_providers(),"configured_provider":"CPUExecutionProvider",
      "threads":{"intra":2,"inter":1},"revision":MODEL_REVISION,"threshold":REVIEW_MARGIN,
      "packages":{name:md.version(name) for name in ("numpy","onnxruntime","tokenizers")},
      "files":files},indent=2))
if __name__=="__main__":
    main(Path(sys.argv[1]))
