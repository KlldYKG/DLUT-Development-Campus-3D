"""Shared paths and provenance for isolated KB-Campus candidates."""
import hashlib, json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def target():
    path = Path(os.environ.get("KB_BUILD", ROOT / "build/candidates/R11-local")).resolve()
    if path == ROOT / "build":
        raise ValueError("The build directory contains source data. Choose a new subdirectory for KB_BUILD.")
    return path


def digest(path):
    with Path(path).open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
        return h.hexdigest()


def timeline(base):
    meta = json.loads((base/"shots.json").read_text(encoding="utf8"))
    i = 1
    for n, sh in enumerate(meta["shots"], 1):
        if (sh["id"] != f"S{n:02}" or sh["start"] != i or sh["frames"] < 1
                or sh["end"] != i + sh["frames"] - 1):
            raise ValueError(f"Invalid shot at frame {i}")
        i += sh["frames"]
    if i < 2 or i-1 != meta["total_frames"] or meta["fps"] != 30:
        raise ValueError("Invalid timeline")
    return meta


def identity(base):
    return {name: digest(base/name) for name in ("KB-Campus.blend", "shots.json")}


def batch(base, folder, options):
    folder = Path(folder).resolve()
    if base not in folder.parents or (ROOT/"build/frames").resolve() in [folder,*folder.parents]:
        raise ValueError("Use an output folder inside the selected candidate")
    folder.mkdir(parents=True, exist_ok=True)
    stamp = folder/"batch.json"
    record = dict(identity(base), settings=options)
    if stamp.exists():
        if json.loads(stamp.read_text()) != record:
            raise ValueError("Batch mismatch. Use a fresh directory")
    else:
        if any(folder.iterdir()):
            raise ValueError("Unidentified existing frames")
        with stamp.open("x") as f:
            json.dump(record,f,indent=2)
    return digest(stamp)


def receipt(path, token):
    return token + " " + digest(path)


def verified(path, token):
    proof = path.with_suffix(".sha256")
    return path.is_file() and proof.is_file() and proof.read_text() == receipt(path,token)


def certify(base):
    from PIL import Image
    folder=base/"frames"
    stamp=folder/"batch.json"
    data=json.loads(stamp.read_text())
    if any(data.get(k)!=v for k,v in identity(base).items()):
        raise ValueError("Incorrect model or timeline")
    token=digest(stamp)
    for sh in timeline(base)["shots"]:
        sid=sh["id"]
        for i in range(sh["start"], sh["end"]+1):
            p=folder/sid/f"{sid}_{i:04}.png"
            if not verified(p,token):
                raise ValueError(f"Missing or altered frame {p}")
            with Image.open(p) as im:
                im.load()
                if im.format!="PNG" or im.size!=(1920,1080):
                    raise ValueError(str(p))
    return token
