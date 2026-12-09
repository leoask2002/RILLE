"""Verify the published-layout image payloads inside the frozen Paper 3 PDF."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from PIL import Image
from pypdf import PdfReader


HERE = Path(__file__).resolve().parent


def pixels(image):
    rgb = image.convert("RGB")
    return (rgb.width, rgb.height, hashlib.sha256(rgb.tobytes()).hexdigest())


def verify(path, pins):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != pins["submitted_pdf_sha256"]:
            raise ValueError("This is not the frozen submitted V18 PDF")
    reader = PdfReader(path, strict=True)
    output = []
    for page, entries in pins["embedded_pixels"].items():
        expected = {(v["width"], v["height"], v["rgb_sha256"]): v["role"] for v in entries}
        arrays = [(pixels(member.image), member.image) for member in reader.pages[int(page) - 1].images]
        if Counter(signature for signature, _ in arrays) != Counter(expected.keys()):
            raise ValueError(f"Unexpected embedded image payloads on page {page}")
        output.extend((expected[signature], image) for signature, image in arrays)
    return output


def verify_stereo_layout(path, reformatted, pins):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != pins["archived_source_exports"]["notion-stereo-support.png"]:
        raise ValueError("Unexpected original stereo-coverage export")
    with Image.open(path) as image:
        original = image.convert("RGB")
    submitted = reformatted.convert("L")
    marker, support = (248, 248, 248), (66, 219, 213)
    seen = Counter()
    for row in range(65):
        v = (row + 0.5) / 65
        for column in range(65):
            u = (column + 0.5) / 65
            cell = original.getpixel((888 + int(u * 417), 218 + int(v * 417)))
            shown = submitted.getpixel((1145 + int(u * 702), 9 + int(v * 696))) < 145
            if shown != (cell in (marker, support)):
                raise ValueError(f"Submitted mosaic differs at cell {(row, column)}")
            seen[cell] += 1
    expected = pins["figure_06"]
    if seen[support] != expected["occupied_cells"] or seen[marker] != expected["display_marker_cells"]:
        raise ValueError("Mosaic support or marker count differs")
    print(f"Figure 6 displays {seen[support]} occupied cells and {seen[marker]} rover-marker cells.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--extract", type=Path, help="Optional new output directory for decoded PNGs")
    parser.add_argument("--legacy-stereo", type=Path, help="Optional original stereo-coverage PNG")
    args = parser.parse_args()
    pins = json.loads((HERE / "figure-payload-validation.json").read_bytes())
    members = verify(args.pdf, pins)
    if args.legacy_stereo is not None:
        verify_stereo_layout(args.legacy_stereo, dict(members)["figure-06-submitted"], pins)
    if args.extract is not None:
        args.extract.mkdir()
        for name, image in members:
            image.save(args.extract / (name + ".png"))
    print(f"Verified {len(members)} embedded image payloads on pages 8, 9 and 13.")


if __name__ == "__main__":
    main()
