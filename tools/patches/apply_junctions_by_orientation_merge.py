#!/usr/bin/env python3
"""
Caller merge: a breakend within one chromosome is merged by its orientation.

  Laboratory instruction of 23 Dec 2026 (check c, to be fixed with the
  merge fixes): the same event is listed as a deletion and as an
  inversion-type row with the same ends. First of three commits.

  The cause. One caller writes every junction as a pair of breakends
  (SVTYPE=BND), a deletion among them. SURVIVOR reads a breakend with both
  ends on one chromosome as an inversion with strands + +, without looking
  at its orientation. The merge requires the same type, so that record
  cannot join the deletion records of the other callers. It forms a row of
  its own, typed INV, at the same two positions. Two things follow, and
  the second is the larger:
    - where other callers hold a low-support inversion record at the same
      ends, the junction is listed twice, as a deletion and as an
      inversion;
    - where the breakend caller and one other caller see a deletion, the
      row is typed by the first record SURVIVOR reads, and a deletion two
      callers report is listed as an inversion.

  bin/type_breakends_by_orientation.py (new)
      Runs on the copy of each caller's file that enters the merge, after
      the mates are collapsed. A breakend whose mate is on the same
      chromosome is read by its orientation, which is in its ALT field
      (VCF 4.2): with the lower position first, + - is a deletion, - + a
      tandem duplication, + + and - - an inversion. A deletion or a
      duplication is written at the lower position as a record of that
      type, with END, SVLEN, STRANDS and the caller's own ALT kept in
      BND_ALT; its mate is dropped. Not changed: a breakend between two
      chromosomes, a breakend with an inversion orientation, every record
      that is not a breakend, and a breakend whose ALT cannot be read. The
      published caller files are not touched. The script names no gene,
      locus or caller: the rule is the orientation. It also holds the two
      functions the later commits use to read a caller's record and a row
      of the table in the same words.

  modules/local/survivor_merge.nf
      One more value in the input, and the step between the collapse of
      the mates and the merge when it is set.

  subworkflows/local/t2t_track.nf, conf/panels.config,
  subworkflows/local/utils.nf
      The value comes from a new key of the panel block,
      junctions_by_orientation, set for aWGS_AL_v2 only and listed among
      the keys that are not files. A block without the key merges as
      before, so the legacy panels are not touched.

  tests/test_type_breakends_by_orientation.py (new)
      Constructed records: the four ALT forms, the type from either mate,
      a file converted with its mates dropped, a second pass that changes
      nothing, the class of a record and of a row; and the wiring (the
      step runs after the collapse and before the merge, only on the
      switch; only aWGS_AL_v2 sets the key; the script is executable). On
      the tree before this commit the 7 wiring checks of 52 fail.

  Not changed, and recorded for the laboratory: for a row between two
  chromosomes, and for an inversion breakend written - -, SURVIVOR's
  strands are + + in most rows whatever the callers wrote. No rule reads
  them there. Writing them from the callers' ALT would change which
  translocation records merge, so it is left for a decision.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/panels.config': [('            collapse_bnd_mates = true\n            // nanomonsv runs as a confirmation layer and adds its three\n', '            collapse_bnd_mates = true\n            // A junction is its two ends and its orientation. Before the\n            // merge a breakend within one chromosome is written as a\n            // deletion or a duplication where its orientation is one\n            // (bin/type_breakends_by_orientation.py). A block without\n            // this key merges as before.\n            junctions_by_orientation = true\n            // nanomonsv runs as a confirmation layer and adds its three\n')], 'modules/local/survivor_merge.nf': [("    tuple val(meta), path(sniffles_vcf_gz), path(cutesv_vcf_gz), path(severus_vcf), path(savana_vcf, stageAs: 'savana_in/*'), val(collapse_mates)\n", "    // The value after it says, in the same way, whether a breakend within\n    // one chromosome is written by its orientation before the merge.\n    tuple val(meta), path(sniffles_vcf_gz), path(cutesv_vcf_gz), path(severus_vcf), path(savana_vcf, stageAs: 'savana_in/*'), val(collapse_mates), val(by_orientation)\n"), ("    def collapse = collapse_mates ? 'yes' : 'no'\n    def savana = savana_vcf.toString().tokenize('/').last() == 'NO_FILE' ? '' : savana_vcf.toString()\n", "    def collapse = collapse_mates ? 'yes' : 'no'\n    // junctions_by_orientation_v1: only for a panel whose block sets\n    // junctions_by_orientation = true.\n    def typed = by_orientation ? 'yes' : 'no'\n    def savana = savana_vcf.toString().tokenize('/').last() == 'NO_FILE' ? '' : savana_vcf.toString()\n"), ('            mv \\${c}.collapsed.vcf \\${c}.vcf\n        done\n', '            mv \\${c}.collapsed.vcf \\${c}.vcf\n        done\n    fi\n\n    # SURVIVOR reads a breakend with both ends on one chromosome as an\n    # inversion, whatever its orientation. A caller that writes a deletion\n    # as a pair of breakends then cannot join the deletion records of the\n    # other callers: the junction is listed a second time, as an inversion.\n    # Such a breakend is written as a deletion or a duplication, by its\n    # orientation, in the copy that enters the merge\n    # (bin/type_breakends_by_orientation.py). The published caller VCFs are\n    # not changed.\n    if [[ "${typed}" == yes ]]; then\n        for c in \\$callers; do\n            type_breakends_by_orientation.py \\${c}.vcf --output \\${c}.typed.vcf\n            mv \\${c}.typed.vcf \\${c}.vcf\n        done\n')], 'subworkflows/local/t2t_track.nf': [('                      params.panels[meta.panel]?.collapse_bnd_mates ? true : false)\n', '                      params.panels[meta.panel]?.collapse_bnd_mates ? true : false,\n                      params.panels[meta.panel]?.junctions_by_orientation ? true : false)\n')], 'subworkflows/local/utils.nf': [("                    'event_merge_complete_rows']\n", "                    'event_merge_complete_rows', 'junctions_by_orientation']\n")]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "junctions_by_orientation_merge_v1", ".jbomerge.bak", EDITS))
