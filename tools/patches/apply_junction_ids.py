#!/usr/bin/env python3
"""
Rearrangements: every row says which junction it belongs to and how far the nearest other junction lies.

One junction is often written as several rows, one per caller, a few bases
apart. The distance within which two rows are the same junction is one row
of the evidence rules (junction_tolerance_bp, 200 bp): the molecules and the
callers of a junction were already read with it. This commit makes it the
only place the distance is written, and writes the grouping into the table,
so that the report reads it and groups nothing itself.

- bin/junction_ids.py (new, general): for every row of the annotated table
  junction_id and junction_rows (rows between the same two chromosomes,
  describing the same thing where the panel counts by orientation, with both
  breakends within the distance; chains are followed; ids are numbered in
  the order of the genome), and nearest_junction_bp and nearest_junction_id
  (the nearest other junction between the same two chromosomes, by the
  larger of the two breakend distances; another kind at the same two places
  reads 0). The two junctions of one exchange that lie further apart than
  the distance are found through the last two columns. A row without two
  positions reads "not assessed". A note at the head of the table states
  the rule. The columns describe; no rule reads them.
- JUNCTION_EVIDENCE runs the script after the description of the evidence,
  for a panel with evidence rules only (aWGS_AL_v2). A panel without rules
  is passed through byte for byte, as before.
- bin/derive_excluded_junctions.py 0.3.0: the distance at which two
  patients carry the same junction is read from the same row of the rules;
  the script no longer holds 200. --tolerance stays for a trial.
- No evidence value changes: the callers of a junction and the count of
  molecules are computed as they were.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/derive_excluded_junctions.py': [('A junction is an artefact when BOTH breakends agree within --tolerance\n(200 bp) in at least --min-patients unrelated patients. Somatic breakpoints\n', 'A junction is an artefact when BOTH breakends agree within the distance\nat which two rows are one junction (junction_tolerance_bp of the evidence\nrules, --rules; --tolerance gives another value for a trial) in at least\n--min-patients unrelated patients. Somatic breakpoints\n'), ('__version__ = "0.2.0"\n', 'sys.path.insert(0, str(Path(__file__).resolve().parent))\nimport evidence_rules  # noqa: E402\n\n__version__ = "0.3.0"\n\nRULES_TABLE = Path(__file__).resolve().parent.parent / "assets" / "al_evidence_rules.tsv"\n'), ('    ap.add_argument("--tolerance", type=int, default=200)\n', '    ap.add_argument("--tolerance", type=int, default=None,\n                    help="Both breakends agree within this many bp. Without "\n                         "it: junction_tolerance_bp of --rules, the distance "\n                         "at which two rows are one junction.")\n    ap.add_argument("--rules", type=Path, default=RULES_TABLE,\n                    help="The evidence rules [assets/al_evidence_rules.tsv].")\n'), ('        return 1\n    try:\n', '        return 1\n    if args.tolerance is None:\n        try:\n            args.tolerance = evidence_rules.load(args.rules)["junction_tolerance_bp"]\n        except evidence_rules.RulesError as exc:\n            sys.stderr.write(f"derive_excluded_junctions: {exc}\\n")\n            return 1\n    try:\n')], 'modules/local/junction_evidence.nf': [(' *                                 default_view where the panel has rules\n */\n', ' *                                 default_view where the panel has rules\n *\n * junction_ids_v1: where the panel has rules the table also says which\n * rows are one junction (junction_id, junction_rows) and how far the\n * nearest other junction lies (nearest_junction_bp, nearest_junction_id).\n * The distance is junction_tolerance_bp of the same rules, the row the\n * molecules and the callers of a junction are read with. The report\n * reads the columns and groups nothing itself.\n */\n'), ('            --output ${meta.id}.leukemia_annotated.tsv\n', '            --output described.tsv\n\n        # which rows are one junction, and the nearest other junction\n        junction_ids.py \\\\\n            --table  described.tsv \\\\\n            --rules  ${rules} \\\\\n            --output ${meta.id}.leukemia_annotated.tsv ${type_arg}\n'), ("            describe_junction_evidence.py: \\$(describe_junction_evidence.py --version 2>&1 | awk '{print \\$NF}')\n        END_VERSIONS\n", "            describe_junction_evidence.py: \\$(describe_junction_evidence.py --version 2>&1 | awk '{print \\$NF}')\n            junction_ids.py: \\$(junction_ids.py --version 2>&1 | awk '{print \\$NF}')\n        END_VERSIONS\n")], 'tests/test_excluded_junctions.py': [('\n    print(f"\\n{PASSES} passed, {len(FAILURES)} failed")\n', '\n    print("The distance comes from the evidence rules")\n    # the two junctions of the first check lie 150 and 100 bp apart\n    d = fresh("rules")\n    with open(d / "tight.tsv", "w") as fh:\n        fh.write("rule\\tvalue\\tunit\\tmeaning\\n")\n        for line in (REPO / "assets" / "al_evidence_rules.tsv").read_text().splitlines():\n            f = line.split("\\t")\n            if line.startswith("#") or f[0] == "rule":\n                continue\n            fh.write("\\t".join(["junction_tolerance_bp", "50"] + f[2:]\n                               if f[0] == "junction_tolerance_bp" else f) + "\\n")\n    p, got = derive(d, two, "--rules", str(d / "tight.tsv"))\n    check("a rules table with 50 bp: the two patients no longer agree",\n          p.returncode == 0 and got == [], f"{p.returncode} {got} {p.stderr}")\n    p, got = derive(fresh("given"), two, "--rules", str(d / "tight.tsv"),\n                    "--tolerance", "200")\n    check("--tolerance, for a trial, is used in place of the rule",\n          p.returncode == 0 and len(got) == 1 and got[0][4] == "200",\n          f"{p.returncode} {got} {p.stderr}")\n    p, got = derive(fresh("norules"), two, "--rules", str(d / "absent.tsv"))\n    check("no rules table and no --tolerance: error, nothing written",\n          p.returncode != 0 and got == [] and "evidence rules" in p.stderr,\n          f"{p.returncode} {got} {p.stderr}")\n    code = DERIVE.read_text().split(\'\\"\\"\\"\', 2)[2]\n    check("the script holds no number for the distance",\n          "default=200" not in code and "tolerance=200" not in code)\n\n    print(f"\\n{PASSES} passed, {len(FAILURES)} failed")\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "junction_ids_v1", ".junctionids.bak", EDITS))
