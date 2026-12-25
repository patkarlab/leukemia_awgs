#!/usr/bin/env python3
"""
The table of pharmacogenomic positions gains one column: the allele
fraction the caller gives with the genotype of a position.

bin/pgx_prepare_calls.py 0.4.0 writes allele_fraction after genotype: the
AF of the record of the phased call file over the position, as the caller
gives it; "not given" where that record has none; "not applicable: no
record of the call file at the position" where the position is read from
the reference blocks. It is a fact for the reader. No state, no allele and
no gate reads it, the call file handed to the engine is unchanged, and no
other cell of the table changes.

Why: the report shows, beside each position, the allele fractions a
heterozygous variant is predicted to show under the copy number hypothesis
the reader chooses. The measured fraction has to stand beside them.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/pgx_prepare_calls.py': [('                   copies, genotype quality, genotype, phase set\n', '                   copies, genotype quality, genotype, the allele fraction\n                   the caller gives with that genotype, phase set\n'), ('__version__ = "0.3.0"\n', '__version__ = "0.4.0"\n'), ('\ndef pair_statement(pair, by_id, variants):\n', '\ndef fraction_of(p, variants):\n    """The allele fraction of the record of the call file over the position,\n    as the caller gives it: the record whose genotype the table shows. A\n    fact for the reader; no state and no allele is read from it."""\n    first, last = p["pos"], p["pos"] + len(p["ref"]) - 1\n    here = [r for r in variants if r[0] == p["chrom"] and r[1] <= last and r[2] >= first]\n    if not here:\n        return "not applicable: no record of the call file at the position"\n    given = sample_fields(here[0][3]).get("AF", ".")\n    return given if given not in (".", "") else "not given"\n\n\ndef pair_statement(pair, by_id, variants):\n'), ('            p["genotype_quality"] = quality_of(p, variants, blocks)\n            if p["state"] == "variant":\n', '            p["genotype_quality"] = quality_of(p, variants, blocks)\n            p["allele_fraction"] = fraction_of(p, variants)\n            if p["state"] == "variant":\n'), ('                "min_depth", "copies", "genotype_quality", "genotype", "phase_set"]\n', '                "min_depth", "copies", "genotype_quality", "genotype", "allele_fraction", "phase_set"]\n')], 'tests/test_pharmacogenomics.py': [('          xm.get("rsX3"))\n    check("one X: below the single-copy gate, and a block not genotyped as reference: no call",\n', '          xm.get("rsX3"))\n    check("allele fraction: of the record of the call file as the caller gives it, not given where the record "\n          "has none, not applicable where the call file has no record",\n          (xm["rsX2"]["allele_fraction"], xm["rsX3"]["allele_fraction"], xm["rsA1"]["allele_fraction"],\n           xm["rsX1"]["allele_fraction"]) == ("0.98", "0.31", "not given",\n                                              "not applicable: no record of the call file at the position"),\n          [xm[k]["allele_fraction"] for k in ("rsX2", "rsX3", "rsA1", "rsX1")])\n    check("allele fraction: the column stands after the genotype, and no cell of it is empty",\n          (tmp / "pos_xm.tsv").read_text().splitlines()[2].split("\\t")[-3:] == ["genotype", "allele_fraction", "phase_set"]\n          and all(r["allele_fraction"] for r in xm.values()), (tmp / "pos_xm.tsv").read_text().splitlines()[2])\n    check("one X: below the single-copy gate, and a block not genotyped as reference: no call",\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "pgx_position_fraction", ".pgx_position_fraction.bak", EDITS))
