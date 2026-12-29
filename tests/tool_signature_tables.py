#!/usr/bin/env python3
"""
tool_signature_tables.py

What the methylation tool says of every signature in every lineage, from its own tables and by
its own code: run by tests/test_report_signatures.py in the environment of the tool, which it
only reads. The scores are made here from the reference cases of the tool: below all of them,
in their middle, above all of them. No sample is read.

  python -B tests/tool_signature_tables.py TOOL_DIR OUT.json

OUT.json: {assessed: {lineage: [key]}, cases: [{lineage, at, data}]}. `assessed`: what the status table
of the tool says of the undiluted sample. `data`: the parts of the file of figures the report reads the
signatures from, without the matrices of the reference cases.
"""

import json
import sys
from pathlib import Path

LINEAGES = {"AML": ("myeloid", None), "BALL": ("b lineage", None), "TALL": ("t lineage", None), "MDS": ("myeloid", "MDS"), "MPAL": ("mixed", None)}


def main(tool, out):
    sys.path.insert(0, tool)
    import numpy as np
    from evaluation import signature_details_html as details
    from evaluation import signature_rows as rows
    ref, status, labels = rows.load_reference(), rows.load_status(), rows.row_labels()
    myelodysplastic = next(str(c) for c in sorted(set(ref["reference_class"])) if rows.is_myelodysplastic_class(str(c)))
    retired = set(rows.RETIRED_DISPLAY_ROWS)                 # computed and stored, but not shown to a reader by the tool
    held = {"assessed": {}, "cases": []}
    for lineage, (gate, call) in LINEAGES.items():
        held["assessed"][lineage] = sorted(sig for (sig, column), st in status.items() if column == lineage and sig not in retired and st["levels"][rows.UNDILUTED]["band"] != rows.BAND_NOT_ASSESSED)
        for at in ("below", "middle", "above"):
            scores = {}
            for sig in ref["signatures"]:
                values = rows.reference_scores(ref, sig, lineage, rows.UNDILUTED)
                if not len(values):
                    values = rows.reference_scores(ref, sig, "AML", rows.UNDILUTED)
                if len(values):
                    room = 1 + 6 * float(np.std(values))
                    scores[sig] = {"below": float(values.min()) - room, "middle": float(np.median(values)), "above": float(values.max()) + room}[at]
            direct = {"below": -50.0, "middle": 0.0, "above": 50.0}[at]
            jung, cimp = {"score": direct, "n_regions_with_read": 60, "genome_coverage_x": 1.0}, {"score": direct, "n_sites_with_read": 900, "total_calls": 900, "genome_coverage_x": 1.0}
            section = rows.evaluate_signature_rows(scores=scores, gate_lineage=gate, sparsh_call=myelodysplastic if call else None, route=rows.REQUIRED_ROUTE, correction=rows.REQUIRED_CORRECTION, jung84=jung, cimp_borssen=cimp)
            for name in ("rows", "not_assessed"):
                section[name] = [r for r in section[name] if r["key"] not in retired]
            section["all_rows"] = [r["key"] for r in section["rows"]] + [r["key"] for r in section["not_assessed"]]
            _html, js = details.build_signature_detail_payload_and_html(
                sample_id="MADEUP", eff_lineage=lineage, is_mpal_case=lineage == "MPAL", displayed_sig_pairs=[(k, labels[k]) for k in section["all_rows"]], gene_map={},
                signatures_dict={"scores": scores, "reference_percentiles_approx": {}}, norms_by_sig={}, jung84=jung, cimp_borssen=cimp)
            payload = json.loads(js[js.index("{"):].rstrip().rstrip(";"))
            for entry in payload["signatures"].values():
                for name in [n for n in entry if n in ("jung84_ref", "cimp_ref", "regions", "sites") or n.endswith("_b64")]:
                    entry.pop(name)
            payload["cohorts"] = {k: {"n_cases": v["n_cases"]} for k, v in payload["cohorts"].items()}
            held["cases"].append({"lineage": lineage, "at": at, "data": {"signature_rows": section, "sig_detail": payload}})
    Path(out).write_text(json.dumps(held))


if __name__ == "__main__":
    main(*sys.argv[1:3])
