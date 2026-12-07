import json, sys
A, B = (json.load(open(p)) for p in sys.argv[1:3])
def walk(a, b, path):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in ("session_uid", "is_evaluated", "original"): continue
            if k not in a: print(f"+ {path}/{k}"); continue
            if k not in b: print(f"- {path}/{k}"); continue
            walk(a[k], b[k], f"{path}/{k}")
    elif a != b: print(f"~ {path}: {json.dumps(a, ensure_ascii=False)[:200]} -> {json.dumps(b, ensure_ascii=False)[:200]}")
walk(A, B, "")
