"""Verify submitted Table 7 against the cited JPL publication."""

import argparse
import hashlib
import json
import re
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader


SUBMITTED_SHA = "0d91cb5d9a9306f7a898aea9fa66c1399cdb63ed7a550a5fac9031fcbda55f57"
JPL_SHA = "8552192c3f060c43382518d94f13f0529e50693c70cb9283ff18d47604f4d85d"


def read_page(path, expected_digest, page_number):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_digest:
        raise ValueError(f"{path}: expected SHA-256 {expected_digest}, found {digest}")
    return PdfReader(BytesIO(data), strict=True).pages[page_number - 1].extract_text()


def table_section(text, start, end):
    _, marker, section = text.partition(start)
    section, boundary, _ = section.partition(end)
    if not marker or not boundary:
        raise ValueError(f"Could not isolate {start!r} through {end!r}")
    return section


def row(section, label, unit=""):
    decimal = r"(\d+\.\d+)" + unit
    pattern = rf"{re.escape(label)}\s+{decimal}\s+{decimal}\s+(\d+)\s*/\s*(\d+)"
    matches = re.findall(pattern, section)
    if len(matches) != 1:
        raise ValueError(f"Expected one row for {label!r}, found {len(matches)}")
    mean, p99, over_5, total = matches[0]
    return {
        "mean_m": float(mean), "p99_m": float(p99),
        "over_5_m": int(over_5), "panoramas": int(total),
    }


def audit(submitted, jpl):
    submission = read_page(submitted, SUBMITTED_SHA, 9)
    primary_source = read_page(jpl, JPL_SHA, 6)
    table7 = table_section(submission, "Published configuration", "For matched query errors")
    table_i = table_section(primary_source, "TABLE I:", "TABLE II:")
    table_iii = table_section(primary_source, "TABLE III:", "TABLE IV:")
    # Limit the sensitivity reference to the panorama-pair count block.
    pair_count = table_section(table_iii, "Stereo Pairs", "Max Stereo")
    published = {
        "table_i_full": row(table_i, "Modified Census (Ours)", "m"),
        "table_iii_one_pair_max": row(pair_count, "1 pair max", "m"),
    }
    reported = {
        "table_i_full": row(table7, "Full Censible configuration"),
        "table_iii_one_pair_max": row(
            table7, "Single stereo pair per panorama in input sensitivity study"
        ),
    }
    if reported != published:
        raise ValueError(f"Table 7 differs from JPL: {reported!r} versus {published!r}")
    return {
        "submitted_pdf_sha256": SUBMITTED_SHA,
        "submitted_pdf_page": 9,
        "jpl_pdf_sha256": JPL_SHA,
        "jpl_pdf_page": 6,
        "verified_rows": published,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submitted", type=Path, help="Frozen submitted Paper 3 V18 PDF")
    parser.add_argument("jpl", type=Path, help="Nash et al. ICRA 2024 PDF from JPL")
    args = parser.parse_args()
    try:
        result = audit(args.submitted, args.jpl)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
