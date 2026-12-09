"""Recover four submitted plates as PNGs without recompressing their image streams."""

import argparse
from binascii import crc32
from decimal import Decimal
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
from struct import pack

from PIL import Image
from pypdf import PdfReader


PINS = Path(__file__).with_name("figure-payload-validation.json")
PLATES = (
    ("figure-02-submitted", 4, "/Im2"),
    ("figure-04-submitted", 8, "/Im4"),
    ("figure-05-submitted", 9, "/Im5"),
    ("figure-06-submitted", 9, "/Im6"),
)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def chunk(tag, data):
    return pack(">I", len(data)) + tag + data + pack(">I", crc32(tag + data))


def flate_rgb(image):
    width, height = int(image["/Width"]), int(image["/Height"])
    parameters = image["/DecodeParms"]
    if (
        image["/Subtype"] != "/Image"
        or image["/Filter"] != "/FlateDecode"
        or image["/ColorSpace"] != "/DeviceRGB"
        or image["/BitsPerComponent"] != 8
        or parameters.get("/BitsPerComponent") != 8
        or parameters.get("/Columns") != width
        or parameters.get("/Colors") != 3
        or not 10 <= parameters.get("/Predictor", 0) <= 15
    ):
        raise ValueError("Expected a Flate-encoded, 8-bit RGB image with a PNG predictor")
    # Pinned pypdf exposes decoded bytes through get_data() and original stream bytes here.
    return width, height, image._data


def png_from_image(image):
    width, height, compressed = flate_rgb(image)
    header = pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = PNG_MAGIC + chunk(b"IHDR", header) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    with Image.open(BytesIO(png)) as restored:
        restored.verify()
    with Image.open(BytesIO(png)) as restored:
        rgb_sha = sha256(restored.tobytes()).hexdigest()
    return png, {
        "width": width,
        "height": height,
        "idat_sha256": sha256(compressed).hexdigest(),
        "idat_bytes": len(compressed),
        "rgb_sha256": rgb_sha,
        "recovered_png_sha256": sha256(png).hexdigest(),
    }


def placement(page, name):
    """Read the image's exact affine transform in PDF page coordinates."""
    matrix = (1, 0, 0, 1, 0, 0)
    stack = []
    draws = []
    for operands, operator in page.get_contents().operations:
        if operator == b"q":
            stack.append(matrix)
        elif operator == b"Q":
            matrix = stack.pop()
        elif operator == b"cm":
            a, b, c, d, e, f = (Decimal(str(value)) for value in operands)
            A, B, C, D, E, F = matrix
            matrix = (
                a * A + b * C, a * B + b * D, c * A + d * C,
                c * B + d * D, e * A + f * C + E, e * B + f * D + F,
            )
        elif operator == b"Do" and operands == [name]:
            draws.append(matrix)
    if len(draws) != 1:
        raise ValueError(f"Expected one placement of image {name}")
    return [format(value, "f") for value in draws[0]]


def recover(pdf, pins):
    with pdf.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != pins["submitted_pdf_sha256"]:
            raise ValueError("This is not the frozen submitted V18 PDF")
    reader = PdfReader(pdf, strict=True)
    exports = {}
    for role, page, name in PLATES:
        page_object = reader.pages[page - 1]
        image = page_object["/Resources"]["/XObject"][name]
        png, result = png_from_image(image)
        pin, = [p for p in pins["embedded_pixels"][str(page)] if p["role"] == role]
        if any(result[key] != pin[key] for key in ("width", "height", "rgb_sha256")):
            raise ValueError(f"Recovered image differs from the frozen pin for {role}")
        exports[role] = (png, {
            "pdf_page": page, "xobject": name, "page_image_matrix_pt": placement(page_object, name),
            **result,
        })
    return exports


def verify_roundtrip(pdf, exports):
    pages = PdfReader(pdf, strict=True).pages
    if len(pages) != len(exports):
        raise ValueError("Round-trip proof must have one page per recovered plate")
    for page, (role, (_, pin)) in zip(pages, exports.items(), strict=True):
        image, = page["/Resources"]["/XObject"].values()
        width, height, compressed = flate_rgb(image.get_object())
        if (width, height, sha256(compressed).hexdigest()) != (
            pin["width"], pin["height"], pin["idat_sha256"]
        ):
            raise ValueError(f"Round-trip PDF differs for {role}")


def tex_input(exports):
    includes = [
        r"\noindent\includegraphics[width=\textwidth]{" + role + r".png}\clearpage"
        for role in exports
    ]
    return "\n".join([
        r"\documentclass[letterpaper]{article}",
        r"\usepackage{graphicx}",
        r"\pagestyle{empty}",
        r"\begin{document}",
        *includes,
        r"\end{document}",
        "",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True, help="Frozen submitted V18 PDF")
    parser.add_argument("--output", type=Path, help="New directory for the recovered PNGs and proof source")
    parser.add_argument("--verify-roundtrip", type=Path, help="Check a compiled raster-roundtrip.tex")
    args = parser.parse_args()
    if args.output is None and args.verify_roundtrip is None:
        parser.error("Choose --output or --verify-roundtrip")
    pins = json.loads(PINS.read_bytes())
    try:
        exports = recover(args.pdf, pins)
        if args.verify_roundtrip is not None:
            verify_roundtrip(args.verify_roundtrip, exports)
        if args.output is not None:
            args.output.mkdir()
            for role, (png, _) in exports.items():
                (args.output / (role + ".png")).write_bytes(png)
            (args.output / "raster-roundtrip.tex").write_text(tex_input(exports), encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps({
        "submitted_pdf_sha256": pins["submitted_pdf_sha256"],
        "plates": {role: result for role, (_, result) in exports.items()},
        "roundtrip_checked": args.verify_roundtrip is not None,
    }, indent=2))


if __name__ == "__main__":
    main()
