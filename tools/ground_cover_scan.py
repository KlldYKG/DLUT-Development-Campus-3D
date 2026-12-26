import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
from kb_ground_cover import scan

path=Path(sys.argv[sys.argv.index("--")+1])
path.write_text(json.dumps(scan(), ensure_ascii=False, indent=2), encoding="utf-8")
