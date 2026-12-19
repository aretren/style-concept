"""Pack three aligned, static RGBA sprites. Requires Python 3 and Pillow."""
import argparse
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--side", choices=["right", "left"], default="right")
    parser.add_argument("--pivot", nargs=2, type=int, metavar=("X", "Y"))
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]+", args.asset):
        parser.error("Use letters, numbers, underscores or hyphens for the asset ID")
    directions = ["down", "up", args.side]
    frames = []
    for name in directions:
        with Image.open(args.source / (name + ".png")) as image:
            if image.format != "PNG" or image.mode != "RGBA" or image.n_frames != 1:
                parser.error(f"{name}: expected one static RGBA PNG")
            if frames and image.size != frames[0].size:
                parser.error(f"{name}: unequal cell sizes")
            bbox = image.getchannel("A").getbbox()
            if not bbox or min(bbox[:2]) < 1 or bbox[2] >= image.width or bbox[3] >= image.height:
                parser.error(f"{name}: empty sprite or missing transparent margin")
            frames.append(image.copy())

    w, h = frames[0].size
    pivot = args.pivot or [w // 2, h - max(1, round(h / 16))]
    if not (0 <= pivot[0] < w and 0 <= pivot[1] < h):
        parser.error("Pivot outside cell")
    sheet = Image.new("RGBA", (3 * w, h))
    for index, frame in enumerate(frames):
        sheet.paste(frame, (index * w, 0))

    meta = dict(asset=args.asset, cell=[w, h], pivot=pivot, origin="top-left",
                axes=["right", "down"], directions=directions, frames_per_direction=1)
    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output / (args.asset + "_reference.png")
    archive = target.with_suffix(".zip")
    if target.exists() or archive.exists():
        parser.error("Output exists. Choose a new version or directory")
    sheet.save(target)
    with ZipFile(archive, "x", ZIP_DEFLATED) as z:
        z.write(target, target.name)
        z.writestr("reference.json", json.dumps(meta, indent=2))
        for name, frame in zip(directions, frames):
            data = io.BytesIO()
            frame.save(data, format="PNG")
            z.writestr(name + ".png", data.getvalue())
    with ZipFile(archive) as z:
        packed = Image.open(io.BytesIO(z.read(target.name)))
        for i, name in enumerate(directions):
            single = Image.open(io.BytesIO(z.read(name + ".png")))
            cell = packed.crop((i * w, 0, (i + 1) * w, h))
            if cell.tobytes() != single.tobytes() or cell.tobytes() != frames[i].tobytes():
                raise ValueError(f"{name}: pixel mismatch")


if __name__ == "__main__":
    main()
