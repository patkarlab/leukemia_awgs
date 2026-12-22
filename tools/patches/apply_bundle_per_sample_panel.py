#!/usr/bin/env python3
"""
apply_bundle_per_sample_panel.py

The report bundle slices each sample's alignments to that sample's own panel.

The fault
---------
The bundle carries, for every sample, the T2T and hg38 alignments cut down
to the panel, so that the reads behind each call travel with the report.
Which BED they were cut to was decided once per run, from the run-wide
default panel (params.panel), and handed to the script as two environment
variables. In a run that mixes panels every sample was therefore cut to the
default panel's intervals: a sample on another panel lost the reads behind
any call outside them, with nothing in the bundle to say so.

When the variables were not set at all (the script run by hand), the script
fell back to the AML panel's BEDs without a word, and when the BED it had
been given did not exist it wrote one line to stderr and went on, shipping a
bundle without the alignments.

Change
------
  workflows/al_awgs.nf
      Builds one row per sample (sample, panel, T2T BED, hg38 BED) from
      panelPath, the same lookup every other step uses, and stages every
      BED those rows name.
  modules/local/report_bundle.nf
      Takes the rows and the BEDs instead of two run-wide BEDs, writes
      sample_panels.tsv and points the script at it.
  bin/build_report_bundle.sh
      Looks the BED up per sample in that table. PANEL_BED_T2T and
      PANEL_BED_HG38 remain as an explicit override for a run by hand on a
      result set of one panel. The AML fallback is gone: a sample whose
      alignment is to be sliced and for which no BED can be found stops the
      script with a non-zero exit, naming the sample and what to set.

A sample enriched with an older release of the target BED is still sliced
to its panel's current intervals. Those include the few that were not
enriched for it, where it has background reads only; nothing is lost.

Usage
-----
    python3 tools/patches/apply_bundle_per_sample_panel.py --check
    python3 tools/patches/apply_bundle_per_sample_panel.py
    python3 tools/patches/apply_bundle_per_sample_panel.py --revert

Backup: <file>.bundlepanel.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# ---------------------------------------------------------------------------
BUNDLE_SCRIPT = [
    ('''# BUNDLE_NO_BAMS=1 to skip. BUNDLE_BAM_REGIONS to narrow further, e.g.
#   BUNDLE_BAM_REGIONS="chr13:28030000-28040000 chr17:44200000-44220000"
if [[ -z "${BUNDLE_NO_BAMS:-}" ]]; then
''',
     '''# BUNDLE_NO_BAMS=1 to skip. BUNDLE_BAM_REGIONS to narrow further, e.g.
#   BUNDLE_BAM_REGIONS="chr13:28030000-28040000 chr17:44200000-44220000"
#
# Each sample is sliced to its own panel. The pipeline hands over
# PANEL_TABLE, a tab-separated table with a header line and the columns
#   sample  panel  t2t_bed  hg38_bed
# where a BED is an absolute path or a name inside PANEL_BED_DIR. For a run
# by hand on a result set of one panel, PANEL_BED_T2T and PANEL_BED_HG38 name
# the two BEDs for every sample and take precedence over the table. There is
# no default panel: a sample with an alignment and no BED stops the script.

# panel_bed_for <sample> <t2t|hg38>
# Prints the BED for this sample and reference, or nothing when none is known.
panel_bed_for() {
  local sample="$1" which="$2" col=3 name=""
  if [[ "$which" == t2t  && -n "${PANEL_BED_T2T:-}"  ]]; then echo "$PANEL_BED_T2T";  return 0; fi
  if [[ "$which" == hg38 && -n "${PANEL_BED_HG38:-}" ]]; then echo "$PANEL_BED_HG38"; return 0; fi
  if [[ -z "${PANEL_TABLE:-}" || ! -f "${PANEL_TABLE:-}" ]]; then return 0; fi
  if [[ "$which" == hg38 ]]; then col=4; fi
  name=$(awk -F'\\t' -v s="$sample" -v c="$col" 'NR > 1 && $1 == s { print $c; exit }' "$PANEL_TABLE")
  if [[ -z "$name" ]]; then return 0; fi
  if [[ "$name" == /* ]]; then echo "$name"; else echo "${PANEL_BED_DIR:-.}/$name"; fi
}

if [[ -z "${BUNDLE_NO_BAMS:-}" ]]; then
'''),
    ('''          *.t2t.bam)  ref_bed="${PANEL_BED_T2T:-${SCRIPT_DIR}/../assets/AML_panel_t2t_chr.bed}" ;;
          *.hg38.bam) ref_bed="${PANEL_BED_HG38:-${SCRIPT_DIR}/../assets/AML_panel_hg38.bed}" ;;
''',
     '''          *.t2t.bam)  ref_bed="$(panel_bed_for "$s" t2t)" ;;
          *.hg38.bam) ref_bed="$(panel_bed_for "$s" hg38)" ;;
'''),
    ('''        elif [[ -f "$ref_bed" ]]; then
          samtools view -b -L "$ref_bed" -o "$dest" "$bam"
        else
          echo "  - (missing) panel BED for $base: $ref_bed" >&2
          continue
        fi
''',
     '''        elif [[ -n "$ref_bed" && -f "$ref_bed" ]]; then
          samtools view -b -L "$ref_bed" -o "$dest" "$bam"
        else
          # Going on would ship a bundle without the reads its calls were
          # made from, or with reads cut to another panel's intervals.
          echo "ERROR: no panel BED for $base (sample $s): '${ref_bed:-none found}'." >&2
          echo "  The pipeline passes PANEL_TABLE and PANEL_BED_DIR. By hand, set PANEL_BED_T2T and" >&2
          echo "  PANEL_BED_HG38 to the sample's panel BEDs, or BUNDLE_NO_BAMS=1 to leave alignments out." >&2
          exit 1
        fi
'''),
]

# ---------------------------------------------------------------------------
MODULE = [
    ('''    // The panel BEDs are staged rather than resolved relative to the script,
    // because inside a work directory bin/ is staged alone with no assets/
    // beside it. Without them the alignment slicing skips silently and the
    // bundle ships without the reads its calls were made from.
    path panel_bed_t2t
    path panel_bed_hg38
''',
     '''    // One row per sample: id, panel, T2T BED name, hg38 BED name, tab
    // separated. Each sample's alignments are sliced to its own panel, so a
    // run that mixes panels does not cut every sample to the default one.
    val  sample_panels
    // Every BED those rows name. Staged rather than resolved relative to the
    // script, because inside a work directory bin/ is staged alone with no
    // assets/ beside it.
    path panel_beds, stageAs: 'panel_beds/*'
'''),
    ('''        : "${workflow.launchDir}/${outdir}"
    """
    set -euo pipefail

    export PANEL_BED_T2T="\\$(readlink -f ${panel_bed_t2t})"
    export PANEL_BED_HG38="\\$(readlink -f ${panel_bed_hg38})"
''',
     '''        : "${workflow.launchDir}/${outdir}"
    // Each row becomes one quoted argument; the tabs inside it are real.
    def panel_rows = sample_panels.collect { row -> "'${row}'" }.join(' ')
    """
    set -euo pipefail

    printf '%s\\\\n' 'sample\tpanel\tt2t_bed\thg38_bed' ${panel_rows} > sample_panels.tsv
    export PANEL_TABLE="\\$PWD/sample_panels.tsv"
    export PANEL_BED_DIR="\\$PWD/panel_beds"
'''),
]

# ---------------------------------------------------------------------------
WORKFLOW = [
    ('''include { panelName     } from '../subworkflows/local/utils.nf'
''',
     '''include { panelPath     } from '../subworkflows/local/utils.nf'
'''),
    ('''        REPORT_BUNDLE(
            ch_ready,
            file("${projectDir}/bin/build_report_bundle.sh", checkIfExists: true),
            file(params.panels[panelName(params.panel, null)].t2t_chr, checkIfExists: true),
            file(params.panels[panelName(params.panel, null)].hg38,    checkIfExists: true),
''',
     '''        // Each sample's own panel BEDs, by the lookup every other step
        // uses. The bundle slices a sample's alignments to them.
        ch_sample_panels = PREPARE_INPUT.out.minknow_bams
            .map { meta, _inp ->
                [meta.id, meta.panel,
                 file(panelPath(meta, 't2t_chr')).name,
                 file(panelPath(meta, 'hg38')).name].join('\\t')
            }
            .toSortedList()
        ch_panel_beds = PREPARE_INPUT.out.minknow_bams
            .flatMap { meta, _inp -> [panelPath(meta, 't2t_chr'), panelPath(meta, 'hg38')] }
            .unique()
            .map { bed -> file(bed, checkIfExists: true) }
            .collect()

        REPORT_BUNDLE(
            ch_ready,
            file("${projectDir}/bin/build_report_bundle.sh", checkIfExists: true),
            ch_sample_panels,
            ch_panel_beds,
'''),
]

EDITS = {
    "bin/build_report_bundle.sh": BUNDLE_SCRIPT,
    "modules/local/report_bundle.nf": MODULE,
    "workflows/al_awgs.nf": WORKFLOW,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "bundle_per_sample_panel_v1",
                          ".bundlepanel.bak", EDITS))
