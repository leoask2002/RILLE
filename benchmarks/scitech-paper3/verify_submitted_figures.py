"""Verify the raster and vector figures inside the frozen Paper 3 PDF."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
from pypdf.generic import ArrayObject, ByteStringObject, DictionaryObject, IndirectObject, StreamObject


HERE = Path(__file__).resolve().parent


def pixels(image):
    rgb = image.convert("RGB")
    return (rgb.width, rgb.height, hashlib.sha256(rgb.tobytes()).hexdigest())


def canonical_resources(value):
    """Resolve object references and compare decoded streams and their dictionaries."""
    if isinstance(value, IndirectObject):
        return canonical_resources(value.get_object())
    if isinstance(value, StreamObject):
        return {
            "decoded_sha256": hashlib.sha256(value.get_data()).hexdigest(),
            "metadata": {
                str(key): canonical_resources(member)
                for key, member in value.items()
                if key not in ("/Filter", "/Length", "/DecodeParms")
            },
        }
    if isinstance(value, DictionaryObject):
        return {str(key): canonical_resources(member) for key, member in value.items()}
    if isinstance(value, ArrayObject):
        return [canonical_resources(member) for member in value]
    if isinstance(value, ByteStringObject):
        return {"bytes": value.hex()}
    return str(value)


def resource_digest(resources):
    serial = json.dumps(canonical_resources(resources), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serial.encode("utf-8")).hexdigest()


def vector_signature(content, resources, bounds):
    return {
        "bounds_pt": list(bounds),
        "content_sha256": hashlib.sha256(content).hexdigest(),
        "resource_sha256": resource_digest(resources),
    }


def verify_vectors(reader, pins):
    for item in pins["vector_forms"]:
        page = reader.pages[item["page"] - 1]
        form = page["/Resources"]["/XObject"][item["form"]]
        if form["/Subtype"] != "/Form":
            raise ValueError(f"Expected vector payload for Figure {item['figure']}")
        signature = vector_signature(form.get_data(), form["/Resources"], form["/BBox"])
        if signature != item["signature"]:
            raise ValueError(f"Embedded vector payload changed for Figure {item['figure']}")


def verify_rebuilt_vector(path, pin):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != pin["source_pdf_sha256"]:
            raise ValueError(f"Rebuilt Figure {pin['figure']} differs from the archived source PDF")
    page, = PdfReader(path, strict=True).pages
    signature = vector_signature(page.get_contents().get_data(), page["/Resources"], page.mediabox)
    if signature != pin["signature"]:
        raise ValueError(f"Rebuilt Figure {pin['figure']} differs from the submitted form")


def verify(path, pins):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != pins["submitted_pdf_sha256"]:
            raise ValueError("This is not the frozen submitted V18 PDF")
    reader = PdfReader(path, strict=True)
    verify_vectors(reader, pins)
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
    parser.add_argument("--rebuilt-vectors", type=Path, help="Directory with the six rebuilt public-data PDFs")
    parser.add_argument("--rebuilt-plate", type=Path, help="Optional controlled rebuild of Figure 10")
    args = parser.parse_args()
    pins = json.loads((HERE / "figure-payload-validation.json").read_bytes())
    members = verify(args.pdf, pins)
    if args.legacy_stereo is not None:
        verify_stereo_layout(args.legacy_stereo, dict(members)["figure-06-submitted"], pins)
    if args.rebuilt_vectors is not None:
        public = [item for item in pins["vector_forms"] if item["figure"] != 10]
        for item in public:
            verify_rebuilt_vector(args.rebuilt_vectors / item["source_pdf"], item)
        print(f"Verified {len(public)} rebuilt public-data source PDFs byte-for-byte.")
    if args.rebuilt_plate is not None:
        plate, = [item for item in pins["vector_forms"] if item["figure"] == 10]
        verify_rebuilt_vector(args.rebuilt_plate, plate)
        print("Verified the controlled Figure 10 source PDF byte-for-byte.")
    if args.extract is not None:
        args.extract.mkdir()
        for name, image in members:
            image.save(args.extract / (name + ".png"))
    print(f"Verified {len(members)} image payloads and {len(pins['vector_forms'])} vector forms across Figures 1 through 11.")


if __name__ == "__main__":
    main()
