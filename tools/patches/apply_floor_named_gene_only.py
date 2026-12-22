#!/usr/bin/env python3
"""
apply_floor_named_gene_only.py

Support floor, rule for named junctions, tightened: an anchor window no
longer exempts a named junction.

Why
---
Until now a named junction was exempt from the floor when each breakend
lay in the named gene, within named_gene_distance_bp (100 kb) of it, or
in that gene's anchor window. One December validation case, the acute
myeloid one with the inv(3), also carried a junction named
t(6;14)(q25;q32) with 2 molecules: one end inside ARID1B, the other
455 kb from BCL11B, inside the 1.5 Mb BCL11B window. The window made it
exempt and it was reported beside the real, FISH-confirmed lesion.

Laboratory, 21 Dec 2026: a named junction is exempt only when each
breakend lies in the named gene or within 100 kb of it. A breakend that
qualifies only through an anchor window is subject to the floor.

A window still fires its anchor (that is what the window is for); it no
longer carries an exemption. A well-supported enhancer rearrangement
passes the floor on its own figures: the inv(3) of the validation case
has its MECOM-side end 118 kb from the EVI1 span, so the floor now
applies to it, and it passes with 43 molecules and 2 callers.

Change
------
  bin/annotate_al_fusions.py     _named_side: no window test; 0.9.1
  assets/al_evidence_rules.tsv   header says the same
  conf/panels.config             checksum of that file (AL_v2 block)
  tests/test_junction_evidence.py  case 28 rewritten: floor applies, the
                                 junction is reported with 43 molecules
                                 from 2 callers and listed with 2

Usage
-----
    python3 tools/patches/apply_floor_named_gene_only.py --check
    python3 tools/patches/apply_floor_named_gene_only.py
    python3 tools/patches/apply_floor_named_gene_only.py --revert

Backup: <file>.floorgene.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/annotate_al_fusions.py": [
        ('__version__ = "0.9.0"', '__version__ = "0.9.1"'),
        ("    the dictionary partner. It is exempt inside that gene, within `limit`\n"
         "    of it, or inside that gene's anchor window.\"\"\"\n",
         "    the dictionary partner. It is exempt inside that gene or within\n"
         "    `limit` of it. An anchor window does not exempt: a breakend that\n"
         "    reaches the gene only through its window is subject to the floor.\n"
         "    (Laboratory, 21 Dec 2026, after a 2-molecule junction 455 kb from\n"
         "    BCL11B was reported through the window.)\"\"\"\n"),
        ("    if dist <= limit:\n"
         "        return True, \"\"\n"
         "    for tok, _anchor, w_chrom, w_start, w_end, _gs, _ge in windows or ():\n"
         "        if w_chrom == chrom and w_start <= pos <= w_end and tok & matched:\n"
         "            return True, \"\"\n"
         "    return False, f\"{name} {dist} bp from the breakend\"\n",
         "    if dist <= limit:\n"
         "        return True, \"\"\n"
         "    return False, f\"{name} {dist} bp from the breakend\"\n"),
        ("            return \"exempt\", (f\"named; each breakend in the named gene, \"\n"
         "                              f\"within {limit} bp of it or in its anchor \"\n"
         "                              f\"window\")\n",
         "            return \"exempt\", (f\"named; each breakend in the named gene \"\n"
         "                              f\"or within {limit} bp of it\")\n"),
    ],
    "assets/al_evidence_rules.tsv": [
        ("#   - a junction the dictionary names, when a breakend lies further than\n"
         "#     named_gene_distance_bp from the gene the name rests on and outside\n"
         "#     that gene's anchor window;\n",
         "#   - a junction the dictionary names, when a breakend lies further than\n"
         "#     named_gene_distance_bp from the gene the name rests on, whether or\n"
         "#     not it lies in that gene's anchor window;\n"),
        ("# It never applies to a named junction with each breakend in the named gene,\n"
         "# within named_gene_distance_bp of it or in its anchor window, nor to a\n"
         "# lesion-table deletion.",
         "# It never applies to a named junction with each breakend in the named gene\n"
         "# or within named_gene_distance_bp of it, nor to a lesion-table deletion.\n"
         "# An anchor window fires the anchor; it exempts nothing.\n"
         "#"),
    ],
    "conf/panels.config": [
        ("evidence_rules  : '46bc0b0f'", "evidence_rules  : '1aceab2c'"),
    ],
    "tests/test_junction_evidence.py": [
        (" 28. GATA2 with a breakend 118 kb outside the EVI1     named, exempt by the\n"
         "     span, inside the MECOM window                     anchor window\n"
         " 29. the same breakend with the window file withheld   floor applies\n",
         " 28. GATA2 with a breakend 118 kb outside the EVI1     named, floor applies;\n"
         "     span, inside the MECOM window                     reported at 43\n"
         "                                                       molecules, listed at 2\n"
         " 29. the same breakend with the window file withheld   floor applies\n"),
        ("    check(\"GATA2 with a breakend 118 kb outside the EVI1 span: named, \"\n"
         "          \"exempt by the MECOM window\",\n"
         "          r[\"known_pair\"].startswith(\"inv(3)(q21.3q26.2)\")\n"
         "          and r[\"floor\"] == \"exempt\",\n"
         "          f\"{r['known_pair']} | {r['floor']} | {r['floor_basis']}\")\n",
         "    check(\"GATA2 with a breakend 118 kb outside the EVI1 span, in the \"\n"
         "          \"MECOM window: named, the floor applies\",\n"
         "          r[\"known_pair\"].startswith(\"inv(3)(q21.3q26.2)\")\n"
         "          and r[\"floor\"] == \"applies\"\n"
         "          and \"MECOM 118000 bp from the breakend\" in r[\"floor_basis\"],\n"
         "          f\"{r['known_pair']} | {r['floor']} | {r['floor_basis']}\")\n"
         "    f = floored(r, 43, \"Sniffles,Severus\")\n"
         "    check(\"that junction with 43 molecules from 2 callers: reported\",\n"
         "          f[\"reportable\"] == \"yes\" and f[\"evidence\"].startswith(\"at floor\"),\n"
         "          f\"{f['reportable']} | {f['evidence']}\")\n"
         "    f = floored(r, 2, \"Sniffles,CuteSV,Severus\")\n"
         "    check(\"that junction with 2 molecules from 3 callers: listed, not \"\n"
         "          \"reportable\",\n"
         "          f[\"reportable\"] == \"no\" and f[\"evidence\"].startswith(\"below floor\"),\n"
         "          f\"{f['reportable']} | {f['evidence']}\")\n"),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "floor_named_gene_only_v1", ".floorgene.bak", EDITS))
