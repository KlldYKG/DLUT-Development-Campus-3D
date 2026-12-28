"""Compare a rebuilt validation report against the published geometry."""
import json
import sys
from pathlib import Path

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

if __name__ == "__main__":
    expected = read(Path(__file__).resolve().parents[1]/"docs"/"validate.json")["mesh_hashes"]
    report = read(sys.argv[1])
    actual = report["mesh_hashes"]
    changed = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    print(f"{len(expected)} reference meshes, {len(actual)} rebuilt, {len(changed)} differences")
    for k in changed:
        print(k)
    if report["errors"]:
        print(report["errors"])
    sys.exit(int(bool(changed or report["errors"])))
