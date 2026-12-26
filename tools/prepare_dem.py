"""Reassemble the campus DEM from Mapzen Terrarium tiles. Run with Python 3."""
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from PIL import Image

folder = Path(__file__).resolve().parents[1] / "ref" / "dem"


def tile(z, x, y):
    cached = folder / str(z) / f"{x}_{y}.png"
    if not cached.exists():
        url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
        with urlopen(url, timeout=40) as response:
            content = response.read()
        with Image.open(BytesIO(content)) as image:
            image.verify()
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(content)
    with Image.open(cached) as image:
        rgb = np.array(image.convert("RGB"), dtype=np.float32)
    return rgb[:,:,0]*256 + rgb[:,:,1] + rgb[:,:,2]/256 - 32768


if __name__ == "__main__":
    for zoom, first_x, first_y, count in ((13,6866,3126,4),(15,27470,12512,3)):
        rows = []
        for y in range(first_y, first_y+count):
            rows.append(np.hstack([tile(zoom,x,y) for x in range(first_x, first_x+4)]))
        elevation = np.vstack(rows)
        np.save(folder / f"elev_{zoom}.npy", elevation)
        print(zoom, elevation.shape)
