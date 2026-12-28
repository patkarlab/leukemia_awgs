#!/usr/bin/env python3
"""
The constructed example: services that disagree, one that failed, the tables of the bar.
Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "tools/make_report_example.py": [
        ('''SERVICE_MINUTE = "2026-12-24 09:00 UTC"
''',
         '''SERVICE_MINUTE = "2026-12-24 09:00 UTC"
FAILED_SERVICE = "GeneBe"
'''),
        ('''    words = Rules(assets / "small_variant_service_rules.tsv")
''',
         r'''    words = Rules(assets / "small_variant_service_rules.tsv")
    # Of one service one row was not kept from being asked: it could not be reached.
    said = words.value("services_reason", "offline").replace("{service}", FAILED_SERVICE)
    failed = [entries[FAILED_SERVICE] for entries in held["variants"].values() if entries[FAILED_SERVICE]["note"] == said]
    failed[0]["note"] = words.value("services_reason", "unreachable").replace("{service}", FAILED_SERVICE).replace("{error}", "made up: timed out")
    (out / f"{CASE}.variant_services.json").write_text(json.dumps(held, indent=1, sort_keys=True) + "\n")
'''),
        ('''    return [part for name in sorted(stated) for part in ("--run-state", f"{name}={stated[name]}")]


''',
         '''    return [part for name in sorted(stated) for part in ("--run-state", f"{name}={stated[name]}")]


# The entries of the made-up panel: the virtual panels, the uses, and the change that is
# highlighted.
MADE_GENES = [
    ("GENE1", "Lymphoid leukemia|B-lymphoblastic|Germline", "rearranged|germline", "none"),
    ("GENE2", "Myeloid leukemia|Lymphoid leukemia|B-lymphoblastic", "mutated|lost or gained", "gain"),
    ("GENE3", "Myeloid leukemia|Lymphoid leukemia|B-lymphoblastic|MDS/MPN", "mutated|lost or gained", "loss"),
    ("GENE4", "Lymphoma|Germline", "mutated|lost or gained|germline", "loss"),
    ("GENE5", "Lymphoid leukemia|B-lymphoblastic", "rearranged", "none"),
    ("GENE6", "Lymphoma", "mutated|lost or gained", "gain"),
    ("GENE7", "Lymphoid leukemia|B-lymphoblastic|T-lymphoblastic|Lymphoma", "mutated|lost or gained", "loss"),
    ("GENE8", "Myeloid leukemia", "mutated|rearranged", "none"),
    ("GENE11", "Lymphoid leukemia|B-lymphoblastic|Lymphoma", "mutated|lost or gained", "loss"),
    ("GENE12", "Lymphoid leukemia|B-lymphoblastic", "rearranged", "none"),
    ("GENE13", "Myeloid leukemia|Lymphoid leukemia|B-lymphoblastic|Germline|Therapy resistance", "mutated|lost or gained|germline", "loss"),
    ("GENE14", "Lymphoid leukemia|B-lymphoblastic|Therapy resistance", "mutated|lost or gained", "gain"),
    ("GENE15", "Lymphoid leukemia|B-lymphoblastic", "mutated|lost or gained", "loss"),
    ("GENE16", "Other", "drug response", "none"),
    ("GENE17", "Myeloid leukemia", "mutated|lost or gained", "gain"),
    ("GENE18", "Myeloid leukemia|MDS/MPN", "mutated", "none"),
    ("GENE19", "Other", "drug response", "none"),
    ("GENE20", "Lymphoid leukemia|B-lymphoblastic|T-lymphoblastic|Lymphoma|Myeloma", "mutated|lost or gained", "loss"),
    ("GENE21", "Myeloid leukemia|Lymphoid leukemia|B-lymphoblastic", "mutated|lost or gained", "gain"),
    ("GENE22", "Lymphoma|Therapy resistance", "mutated|lost or gained", "gain"),
    ("GENE23", "Lymphoid leukemia|B-lymphoblastic|Germline", "mutated|lost or gained|germline", "loss|gain"),
    ("GENE24", "Myeloid leukemia|MDS/MPN", "mutated|lost or gained", "loss"),
    ("ARRAY_REGION", "Other", "none", "none")]

'''),
        ('''    # The groups are those of the report; the genes are the example's. A gene marked
    # for a loss lies on the one X of a man, one where both copies are of one parent:
    # neither is a driver.
    "report_gene_groups.tsv": [("gene", "groups", "highlight", "highlight_basis")] + [
        (gene, groups, mark, "none" if mark == "none" else "made up") for gene, groups, mark in (
            ("GENE1", "Leukemia|Germline", "none"), ("GENE2", "Leukemia|Myeloid", "gain"), ("GENE3", "Leukemia|MDS/MPN|Myeloid", "loss"),
            ("GENE4", "Lymphoma|Germline", "loss"), ("GENE5", "Leukemia", "none"), ("GENE6", "Lymphoma", "gain"), ("GENE7", "Leukemia|Lymphoma", "loss"),
            ("GENE8", "Myeloid", "none"), ("GENE11", "Leukemia|Lymphoma", "loss"), ("GENE12", "Leukemia", "none"), ("GENE13", "Leukemia|Myeloid|Germline|Therapy resistance", "loss"),
            ("GENE14", "Leukemia|Therapy resistance", "gain"), ("GENE15", "Leukemia", "loss"), ("GENE16", "Other", "none"), ("GENE17", "Myeloid", "gain"),
            ("GENE18", "Myeloid|MDS/MPN", "none"), ("GENE19", "Other", "none"), ("GENE20", "Leukemia|Lymphoma|Myeloma", "loss"), ("GENE21", "Leukemia|Myeloid", "gain"),
            ("GENE22", "Lymphoma|Therapy resistance", "gain"), ("GENE23", "Leukemia|Germline", "loss|gain"), ("GENE24", "Myeloid|MDS/MPN", "loss"), ("ARRAY_REGION", "Other", "none"))],
''',
         '''    # The virtual panels and the uses are those of the report; the genes are the example's.
    # A gene marked for a loss lies on the one X of a man, one where both copies are of one
    # parent: neither is a driver.
    "panel_virtual_panels.tsv": [("gene", "virtual_panels", "used_for")] + [row[:3] for row in MADE_GENES],
    "report_gene_groups.tsv": [("gene", "highlight", "highlight_basis")] + [
        (row[0], row[3], "none" if row[3] == "none" else "made up") for row in MADE_GENES],
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "services that disagree in the constructed example", ".services that disagree in the constructed example.bak", EDITS))
