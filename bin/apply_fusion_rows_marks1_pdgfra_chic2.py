#!/usr/bin/env python3
"""
apply_fusion_rows_marks1_pdgfra_chic2.py

The PDGFRA::CHIC2 row gets no band: the laboratory rejected row E04 of
docs/PHASE1_PROPOSED_FUSION_ROWS.tsv as written, on 21 Dec 2026.

Why
---
CHIC2 is not on aWGS_AL_v2, so the row PDGFRA::CHIC2, del(4)(q12), cannot
be named there. The proposal was to give it a partner_b_band. CHIC2 and
PDGFRA lie in the same band, 4q12, so with the band every small insertion
or deletion in the PDGFRA interval would take the row's name: 28 events in
the 18 stored samples, in every sample, 18 of them one insertion at the
same position.

Decision: the deletion is named only when it spans FIP1L1 to PDGFRA. The
existing row FIP1L1::PDGFRA, del(4)(q12q12), does that. The two genes lie
in separate panel intervals, so the row matches only a junction with one
breakend at each.

Change
------
  assets/panel_consistency_exceptions.tsv
      The reason of the aWGS_AL_v2 exception for PDGFRA::CHIC2 no longer
      says "decision pending"; it gives the decision and why.
  tests/test_fusion_labels.py
      A deletion from FIP1L1 to PDGFRA is named and reportable; a 2 kb
      deletion in the flank of PDGFRA takes no name.
  docs/PHASE1_PROPOSED_FUSION_ROWS.tsv
      The mark on row E04.

The dictionary is not changed, so no call changes. The row stays for the
legacy AML panel, which carries CHIC2.

Usage
-----
    python3 bin/apply_fusion_rows_marks1_pdgfra_chic2.py --check
    python3 bin/apply_fusion_rows_marks1_pdgfra_chic2.py
    python3 bin/apply_fusion_rows_marks1_pdgfra_chic2.py --revert

Backup: <file>.marks1e04.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EXCEPTIONS = [
    ('AL_v2\tdictionary_not_callable\tPDGFRA::CHIC2 (AML)\tKnown when this gate was introduced (phase 1). Decision pending in docs/PHASE1_PROPOSED_FUSION_ROWS.tsv: give the row a partner_b_band, or accept that the pair cannot be named on this panel.\n',
     "AL_v2\tdictionary_not_callable\tPDGFRA::CHIC2 (AML)\tAccepted by the laboratory on 21 Dec 2026 (review table, row E04). CHIC2 is not on aWGS_AL_v2 and lies in the same band as PDGFRA, so a partner_b_band would give this row's name to every small event in the PDGFRA interval (28 in the 18 stored samples). The deletion is named by the FIP1L1::PDGFRA row, which needs one breakend at each gene. The row stays for the legacy AML panel, which carries CHIC2.\n"),
]

REVIEW_TABLE = [
    ('E04\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRA\tCHIC2\tdel(4)(q12)\tAML\tactionable\t\tMLN with PDGFRA rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tCHIC2 is off the panel. PDGFRA is an anchor, so the junction is reported today, without this name. REPLAY PREVIEW: do not accept as written. With the band added, 28 small insertions and deletions inside the PDGFRA interval take the name del(4)(q12) in all 18 stored samples (18 of them one insertion at the same position), because CHIC2 and PDGFRA share band 4q12. Alternatives: keep the row as a standing exception (on T2T CHIC2 lies between FIP1L1 and PDGFRA, and the FIP1L1::PDGFRA row names the deletion), or add the band together with a min_span_bp of your choosing.\t\n',
     'E04\tE existing rows that cannot be named on AL_v2\tadd partner_b_band\tdictionary\tPDGFRA\tCHIC2\tdel(4)(q12)\tAML\tactionable\t\tMLN with PDGFRA rearrangement\tWHO-5\t\tpanel consistency: dictionary_not_callable\tCHIC2 is off the panel. PDGFRA is an anchor, so the junction is reported today, without this name. REPLAY PREVIEW: do not accept as written. With the band added, 28 small insertions and deletions inside the PDGFRA interval take the name del(4)(q12) in all 18 stored samples (18 of them one insertion at the same position), because CHIC2 and PDGFRA share band 4q12. Alternatives: keep the row as a standing exception (on T2T CHIC2 lies between FIP1L1 and PDGFRA, and the FIP1L1::PDGFRA row names the deletion), or add the band together with a min_span_bp of your choosing.\treject as written; the deletion is to be named only when it spans FIP1L1 to PDGFRA (laboratory, 21 Dec 2026). APPLIED: no band is added; the FIP1L1::PDGFRA row names the deletion, and this row is a standing exception on aWGS_AL_v2.\n'),
]

LABEL_TEST = [
    ('''          f"match_quality={row['match_quality']!r} reportable={row['reportable']!r}")


def main() -> int:
''',
     '''          f"match_quality={row['match_quality']!r} reportable={row['reportable']!r}")

    # The 4q12 deletion is named only when it runs from FIP1L1 to PDGFRA.
    row = p.annotate("DEL", p.inside("FIP1L1"), p.inside("PDGFRA"))
    check("a deletion from FIP1L1 to PDGFRA is named and reportable",
          row["known_pair"] != "" and row["match_quality"] == "full"
          and row["reportable"] == "yes",
          f"known_pair={row['known_pair']!r} match_quality={row['match_quality']!r} "
          f"reportable={row['reportable']!r}")
    b = p.outside("PDGFRA", 30000)
    row = p.annotate("DEL", (b[0], b[1] - 2000), b, support="2")
    check("a 2 kb deletion in the flank of PDGFRA takes no name",
          row["known_pair"] == "" and row["reportable"] == "no",
          f"labels {row['gene_a']} x {row['gene_b']}; known_pair={row['known_pair']!r} "
          f"match_quality={row['match_quality']!r} reportable={row['reportable']!r}")


def main() -> int:
'''),
]

EDITS = {
    "assets/panel_consistency_exceptions.tsv": EXCEPTIONS,
    "docs/PHASE1_PROPOSED_FUSION_ROWS.tsv": REVIEW_TABLE,
    "tests/test_fusion_labels.py": LABEL_TEST,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "fusion_rows_marks1_pdgfra_chic2_v1",
                          ".marks1e04.bak", EDITS))
