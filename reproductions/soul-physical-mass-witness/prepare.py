"""Materialize separate SASO observer and UME reference records from the pinned BIPM PDF."""

import argparse
import hashlib
import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path

COMPARISON = "GULFMET.M.M-S2"
EPOCH = COMPARISON + "/SASO-NMCC/Table 3"
ARTIFACTS = ("5 mg", "2 g", "50 g", "1 kg", "2 kg")
SOURCE_SHA256 = "bf03ffc7cd97ad848f3175aaa3e839e48dd0018ed6e4f6797f75282f6f929482"
SOURCE_SIZE = 337497
NUMBER = r"[+-]?\d+(?:,\d+)?"
NOMINAL = r"5\s*mg|2\s*g|50\s*g|1\s*kg|2\s*kg"
ROW_PATTERN = re.compile(
    rf"^(?P<nominal>{NOMINAL})\s+"
    rf"(?P<numbers>{NUMBER}(?:\s+{NUMBER})*)$"
)


def table_rows(text, header, next_header, width):
    if text.count(header) != 1 or next_header not in text:
        raise ValueError("Unexpected table heading")
    section = text.split(header, 1)[1].split(next_header, 1)[0]
    parsed = {}
    for line in section.splitlines():
        row = ROW_PATTERN.fullmatch(line.strip())
        if row is None:
            continue
        nominal = re.sub(r"^(\d+)\s*", r"\1 ", row["nominal"])
        values = tuple(token.replace(",", ".") for token in row["numbers"].split())
        if nominal in parsed or len(values) != width:
            raise ValueError("Duplicate artifact or unexpected table width")
        parsed[nominal] = values
    if set(parsed) != set(ARTIFACTS):
        raise ValueError("Frozen cohort differs from the table")
    return parsed


def write_json(path, record):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2, sort_keys=True, ensure_ascii=True)
        stream.write("\n")


def prepare(pdf, provider, reference):
    contents = pdf.read_bytes()
    if len(contents) != SOURCE_SIZE or hashlib.sha256(contents).hexdigest() != SOURCE_SHA256:
        raise ValueError("PDF differs from opaque source pin")
    text = subprocess.check_output(
        ["pdftotext", "-layout", str(pdf), "-"], encoding="utf-8"
    )
    table1 = "Table 1. The mass stability value"
    table2 = "Table 2. TÜBİTAK UME results"
    table3 = "Table 3. SASO NMCC results"
    next_header = "3.3. Mass difference and uncertainty"
    endpoint_rows = table_rows(text, table1, table2, 5)
    pilot_rows = table_rows(text, table2, table3, 2)
    participant_rows = table_rows(text, table3, next_header, 2)
    provider_rows = []
    reference_rows = []
    for nominal in ARTIFACTS:
        before, after, pilot_average, _drift, pilot_uncertainty = endpoint_rows[nominal]
        reference_deviation, reference_u = pilot_rows[nominal]
        if Fraction(reference_deviation) != Fraction(pilot_average):
            raise ValueError("Table 2 center differs from UME-only Table 1 average")
        if Fraction(reference_u) != Fraction(pilot_uncertainty):
            raise ValueError("Table 2 uncertainty differs from UME Table 1 uncertainty")
        deviation, participant_u = participant_rows[nominal]
        if Fraction(participant_u) <= 0 or Fraction(reference_u) <= 0:
            raise ValueError("Nonpositive expanded uncertainty")
        provider_rows.append(
            {
                "nominal": nominal,
                "epoch": EPOCH,
                "unit": "mg",
                "k": 2,
                "deviation": deviation,
                "expanded_uncertainty": participant_u,
            }
        )
        reference_rows.append(
            {
                "nominal": nominal,
                "reference_deviation": reference_deviation,
                "reference_expanded_uncertainty": reference_u,
                "before_deviation": before,
                "after_deviation": after,
            }
        )
    common = {"comparison": COMPARISON, "source_sha256": SOURCE_SHA256}
    write_json(provider, {**common, "rows": provider_rows})
    write_json(reference, {**common, "rows": reference_rows})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("provider", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    prepare(args.pdf, args.provider, args.reference)


if __name__ == "__main__":
    main()
