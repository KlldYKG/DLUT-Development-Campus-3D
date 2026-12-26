"""Shared metric link geometry for grading, traffic and walk surfaces."""
import json
import math
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parents[1]/"config/roads.json").read_text(encoding="utf8"))
LINKS = {r["id"]: r for r in DATA["links"]}
WALKS = DATA["walks"]


def split_route(rid, points):
    if rid not in LINKS:
        return points, []
    cut = LINKS[rid]["cut"]
    if cut is None:
        return [], points
    if not 2 <= cut < len(points):
        raise ValueError(f"Invalid split for {rid} with {len(points)} points")
    return points[:cut], points[cut-1:]


def check_walk(walk):
    line = walk["line"]
    if not 0 < walk["width"] < 30 or len(line)<2:
        raise ValueError(walk["id"])
    for a,b in zip(line,line[1:]):
        if not math.isfinite(math.dist(a,b)) or math.dist(a,b)<0.01:
            raise ValueError(f'{walk["id"]} invalid segment at {a}')
