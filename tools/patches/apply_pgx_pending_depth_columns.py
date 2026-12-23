#!/usr/bin/env python3
"""
Pending allele classes: two columns that drive the depth facts.

The table of pending allele classes says which repeat and structural classes
are not validated on this assay. The depth facts of the next step are to be
driven by a table, not by a gene named in code.

assets/pgx_pending_alleles.tsv gains two columns:
  depth_facts   yes or no: whether the step of the depth facts writes its
                rows for the class
  compare_with  the entry whose depth the depth of this entry is set against,
                beside the mean depth of the sub-panel; "not applicable"
                where depth_facts is no
The patch adds the columns with "no" and "not applicable" on every row. The
one row that is marked was set through tools/apply_review_rows.py from
docs/COPY_NUMBER_REVIEW_ROWS.tsv: the copy number class of the pending
table, compared with the entry beside it (plan for the rest of the phase,
part E1, approved 23 Dec 2026). The applier sets cells of columns a table
has and adds no column; that is why the columns come by the patch.

The table step reads entry and allele_class alone: no cell of a
pharmacogenomic table changes.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'assets/pgx_pending_alleles.tsv': [("entry\tallele_class\nNUDT15\t*6 and *9 (exon 1 GAGTCG repeat)\nTYMS\t5' untranslated region 28-bp repeat (TSER 2R/3R)\nDHFR\tpromoter 19-bp deletion\nCYP2D6\t*5 whole-gene deletion, duplications and CYP2D6-CYP2D7 hybrid alleles (copy number)\nABO\tc.261delG\nHLA_REGION\tHLA typing for asparaginase: DRB1*07:01, DQA1*02:01, DQB1*02:02\n", '#\n# depth_facts   yes: for this class the step of the depth facts writes what\n#               depth, the gene-level table, the structural table and the\n#               selected hypothesis of the copy number fit hold at the\n#               interval of the entry (<id>.pgx_depth_facts.tsv). Facts only:\n#               no allele and no phenotype is read from them, and the row of\n#               the class stays "pending validation".\n#               no: no such rows for this class.\n# compare_with  the entry whose depth the depth of this entry is set against,\n#               beside the mean depth of the sub-panel; "not applicable"\n#               where depth_facts is no.\n# The table step reads entry and allele_class alone. A row is marked through\n# tools/apply_review_rows.py (docs/COPY_NUMBER_REVIEW_ROWS.tsv).\nentry\tallele_class\tdepth_facts\tcompare_with\nNUDT15\t*6 and *9 (exon 1 GAGTCG repeat)\tno\tnot applicable\nTYMS\t5\' untranslated region 28-bp repeat (TSER 2R/3R)\tno\tnot applicable\nDHFR\tpromoter 19-bp deletion\tno\tnot applicable\nCYP2D6\t*5 whole-gene deletion, duplications and CYP2D6-CYP2D7 hybrid alleles (copy number)\tno\tnot applicable\nABO\tc.261delG\tno\tnot applicable\nHLA_REGION\tHLA typing for asparaginase: DRB1*07:01, DQA1*02:01, DQB1*02:02\tno\tnot applicable\n')], 'tests/test_pharmacogenomics.py': [(' 13. pending allele classes: a row each, and named in the row of the entry\n', ' 13. pending allele classes: a row each, and named in the row of the entry;\n     the two columns of the pending table that drive the depth facts change\n     no cell of the table\n'), ('          "repeat class: pending validation, a result without it is not a negative one" and b["pending_allele_classes"] == ".")\n    check("status, origin and copy number text on every row", all(\n', '          "repeat class: pending validation, a result without it is not a negative one" and b["pending_allele_classes"] == ".")\n    # The pending table with the two columns that drive the depth facts: the table step reads neither.\n    plain_pending = (tmp / "pend.tsv").read_text()\n    (tmp / "pend.tsv").write_text(\n        "# n\\nentry\\tallele_class\\tdepth_facts\\tcompare_with\\nGENEA\\trepeat class\\tno\\tnot applicable\\n"\n        "GENED\\tstructural class\\tyes\\tGENEA\\nGENED\\tsecond class\\tno\\tnot applicable\\n")\n    p_marked, _t_marked = make("t_marked.tsv", 35000)\n    (tmp / "pend.tsv").write_text(plain_pending)\n    check("pending: the columns of the depth facts change no cell of the table", p_marked.returncode == 0 and\n          (tmp / "t_marked.tsv").read_bytes() == (tmp / "t.tsv").read_bytes(), p_marked.stderr[-300:])\n    check("status, origin and copy number text on every row", all(\n'), ('    check(f"the pipeline\'s {f}: every entry is an entry of the panel", not stray, stray)\nrl = {r["key"]: r["value"] for r in table(real / "pgx_rules.tsv")}\n', '    check(f"the pipeline\'s {f}: every entry is an entry of the panel", not stray, stray)\npend = table(real / "pgx_pending_alleles.tsv")\ncheck("the pipeline\'s pending table: a class is marked for the depth facts or not, and nothing else",\n      all(r.get("depth_facts") in ("yes", "no") for r in pend), [r.get("depth_facts") for r in pend])\ncheck("the pipeline\'s pending table: a marked class names the entry to compare with, an entry of the panel that "\n      "is not its own; no other class names one",\n      all((r["compare_with"] in ents and r["compare_with"] != r["entry"]) if r["depth_facts"] == "yes"\n          else r["compare_with"] == "not applicable" for r in pend), [(r["entry"], r.get("compare_with")) for r in pend])\ncheck("the pipeline\'s pending table: entry and class name one row", len({(r["entry"], r["allele_class"]) for r in pend}) == len(pend))\nrl = {r["key"]: r["value"] for r in table(real / "pgx_rules.tsv")}\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "pgx_pending_depth_columns_v1", ".pending_depth.bak", EDITS))
