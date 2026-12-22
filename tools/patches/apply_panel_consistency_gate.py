#!/usr/bin/env python3
"""
apply_panel_consistency_gate.py

The panel consistency check learns the unified panel and becomes the first
gate of every run.

The fault
---------
bin/check_panel_consistency.py compared a panel's BEDs and, on request,
asked whether the dictionary's genes were on the panel. It was run by hand,
found its files by the assets/<PANEL>_panel_* naming, which aWGS_AL_v2 does
not follow, and knew nothing of the per-gene BED, the anchors or the lesion
table. Nothing in the pipeline ran it. So on aWGS_AL_v2 nothing checked that

  - every constituent of a comma-joined interval label is the name of a
    feature in the per-gene BED, which is how the annotator resolves it;
  - every dictionary row can be named at all on the panel;
  - a row whose two partners share one merged interval has a minimum span,
    without which every small deletion in that interval takes its name;
  - an anchor is listed once and names something on the panel.

Change
------
  bin/check_panel_consistency.py (0.2.0, rewritten as one edit; the whole of
  the previous text is the expected text)
      Every file can be named on the command line; the legacy form
      (--panel AML [--dictionary]) still works. New checks on the per-gene
      BED, the dictionary, the anchors and the lesion targets, in the
      panel's disease scope. The two T2T BEDs are compared interval by
      interval, not by base count. Each finding has a check name and an
      item; --exceptions accepts findings listed with a reason, and an
      exception that matches nothing is itself a finding. --out writes
      every finding. The script's own header lists the checks.
  nextflow.config
      panel_consistency_exceptions, skip_panel_consistency.
  workflows/al_awgs.nf
      PANEL_GATE runs first; a sample is released to the enrichment gate
      only when its panel has passed.
  conf/modules.config, conf/envs.config
      Publishing and environment for PANEL_CONSISTENCY.

New files, written directly: modules/local/panel_consistency.nf,
subworkflows/local/panel_gate.nf, assets/panel_consistency_exceptions.tsv,
tests/test_panel_consistency.py.

No call changes: the check reads the tables and decides nothing about a
junction.

Usage
-----
    python3 tools/patches/apply_panel_consistency_gate.py --check
    python3 tools/patches/apply_panel_consistency_gate.py
    python3 tools/patches/apply_panel_consistency_gate.py --revert

Backup: <file>.panelgate.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# ---------------------------------------------------------------------------
NEXTFLOW_CONFIG = [
    ("""    // Skips the depth and run-report checks of the declared enrichment BED.
    // The sheet column is still required and the status is still written.
    skip_enrichment_check  = false
""",
     """    // Skips the depth and run-report checks of the declared enrichment BED.
    // The sheet column is still required and the status is still written.
    skip_enrichment_check  = false
    // Skips the first gate of the run: the check of each panel's BEDs and of
    // the fusion tables against the panel (bin/check_panel_consistency.py).
    skip_panel_consistency = false
"""),
    ("""    al_fusion_anchors = "${projectDir}/assets/al_fusion_anchors.tsv"
""",
     """    al_fusion_anchors = "${projectDir}/assets/al_fusion_anchors.tsv"
    // Findings of the panel consistency check that are accepted, each with
    // its reason. A finding not listed here stops the run. null accepts
    // nothing.
    panel_consistency_exceptions = "${projectDir}/assets/panel_consistency_exceptions.tsv"
"""),
]

WORKFLOW = [
    ("""include { ENRICHMENT_GATE; ENRICHMENT_RECORD } from '../subworkflows/local/enrichment.nf'
""",
     """include { PANEL_GATE } from '../subworkflows/local/panel_gate.nf'
include { ENRICHMENT_GATE; ENRICHMENT_RECORD } from '../subworkflows/local/enrichment.nf'
"""),
    ("""    // 2. Enrichment gate. A sample whose reads contradict the target BED
    //    its sheet row declares stops the run here, before any merge or
    //    realignment. Samples on a panel that declares no enrichment BEDs
    //    pass straight through.
    ENRICHMENT_GATE(PREPARE_INPUT.out.minknow_bams, PREPARE_INPUT.out.minknow_reports)
""",
     """    // 2. Panel gate. Each panel in use is checked once: its BEDs against
    //    each other, and the fusion tables against the panel. A finding
    //    that is not an accepted exception stops the run here.
    PANEL_GATE(PREPARE_INPUT.out.minknow_bams)

    // 2b. Enrichment gate. A sample whose reads contradict the target BED
    //    its sheet row declares stops the run here, before any merge or
    //    realignment. Samples on a panel that declares no enrichment BEDs
    //    pass straight through.
    ENRICHMENT_GATE(PANEL_GATE.out.samples, PREPARE_INPUT.out.minknow_reports)
"""),
]

MODULES_CONFIG = [
    ("""    // Enrichment BED: the measurements and the per-sample record sit beside
    // the on-target QC, which is where the report bundle collects them.
""",
     """    // Panel consistency: one report per panel in use, with the run's
    // other records.
    withName: PANEL_CONSISTENCY {
        publishDir = [ path: { "${params.outdir}/pipeline_info/panel_consistency" }, mode: 'copy',
                       pattern: '*.panel_consistency.{tsv,txt}' ]
    }
    // Enrichment BED: the measurements and the per-sample record sit beside
    // the on-target QC, which is where the report bundle collects them.
"""),
]

ENVS_CONFIG = [
    ("""    withName: ENRICHMENT_STATUS    { conda = params.conda_awgs_sv }
""",
     """    withName: ENRICHMENT_STATUS    { conda = params.conda_awgs_sv }
    withName: PANEL_CONSISTENCY    { conda = params.conda_awgs_sv }   // python3 only
"""),
]

# ---------------------------------------------------------------------------
# bin/check_panel_consistency.py: the whole file, before and after.
OLD_CHECKER = r'''#!/usr/bin/env python3
"""
check_panel_consistency.py
==========================

Cross-checks a panel's four descriptions against each other and reports the
mismatches that would otherwise fail silently.

WHY
---
A panel is described in four places, each consumed by a different part of the
pipeline:

  <PANEL>_panel_targets.tsv    the design table; what was intended
  <PANEL>_panel_t2t_chr.bed    fusion calling, on-target QC, intragenic
                               duplication
  <PANEL>_panel_t2t_NC.bed     the MinKNOW adaptive-sampling configuration
  <PANEL>_panel_hg38.bed       ClairS-TO calling region, ichorCNA mask, the
                               SNV panel filter, tandem duplication

Nothing in the pipeline compares them, and the two failure directions are not
symmetric, because adaptive sampling on the P2i runs against T2T.

The NC_-named T2T BED is the contract with the instrument: it decides whether
reads exist at all. Reads falling outside it are ejected mid-strand, leaving
only off-target depth. The hg38 BED is downstream and decides only whether
data that already exists gets analysed. So:

  on T2T, not on hg38   sequenced at full on-target depth, then excluded from
                        the calling region. Recoverable: rebuild the hg38 BED
                        and re-run the hg38 track over the existing BAMs.

  on hg38, not on T2T   never enriched. Downstream callers are pointed at the
                        region and find close to nothing. NOT recoverable
                        without re-sequencing.

Neither is logged by the pipeline, and the second is silent in a way that
looks like a negative result. That is what makes this worth an explicit check
rather than a code review.

Entirely data-driven: it reads whatever files it is given and holds no gene
list of its own.

Usage:
  check_panel_consistency.py --panel AML
  check_panel_consistency.py --panel ALL --dictionary --strict
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

# Shared reading of panel labels; lives beside this script in bin/.
import panel_labels

# Label components that are not gene symbols. Compound labels arise where
# regions merged during panel construction ('TAL1/STIL' on the legacy
# panels, 'TAL1,STIL' on aWGS_AL_v2), so labels are tokenised rather than
# compared as strings.
SUFFIX = set(panel_labels.SUFFIX_TOKENS)


def tokens(label: str) -> set:
    return set(panel_labels.norm_tokens(label))


def read_bed(path: Path):
    """Return (gene tokens, region count, total bases, bases per chromosome).

    Per-chromosome totals matter because token comparison alone cannot see a
    partial coverage difference: a region can carry the right gene label on
    both references while spanning a much smaller interval on one of them.
    """
    tok, n, bases = set(), 0, 0
    per_chrom: dict = {}
    if not path.exists():
        return tok, n, bases, per_chrom
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith(("#", "track")):
            continue
        f = line.split("\t")
        if len(f) < 4:
            continue
        n += 1
        width = int(f[2]) - int(f[1])
        bases += width
        per_chrom[f[0]] = per_chrom.get(f[0], 0) + width
        tok |= tokens(f[3])
    return tok, n, bases, per_chrom


def compare_chrom_coverage(a: dict, b: dict, label_a: str, label_b: str,
                           tolerance: float):
    """Chromosomes whose covered bases differ by more than `tolerance`.

    Coordinates differ between references, so exact agreement is not expected;
    a large relative difference means the two BEDs are describing different
    designs rather than the same design in different coordinates.
    """
    out = []
    for chrom in sorted(set(a) | set(b), key=lambda c: (len(c), c)):
        va, vb = a.get(chrom, 0), b.get(chrom, 0)
        ref = max(va, vb)
        if ref == 0:
            continue
        if abs(va - vb) / ref > tolerance:
            out.append(f"{chrom}: {label_a} {va:,} bp vs {label_b} {vb:,} bp")
    return out


def read_targets(path: Path):
    tok, n = set(), 0
    if not path.exists():
        return tok, n
    with open(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if (row.get("KEEP") or "").strip().upper() != "Y":
                continue
            n += 1
            tok |= tokens(row.get("GENE_OR_REGION") or "")
    return tok, n


def read_dictionary(path: Path, panel: str):
    """Gene tokens the dictionary names for this panel.

    Rows whose off-panel partner carries an expected cytoband stay resolvable
    without that partner on the panel, so only the on-panel side is required.
    """
    tok = set()
    if not path.exists():
        return tok
    with open(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            disease = (row.get("disease") or "BOTH").strip().upper()
            if disease not in ("BOTH", panel.upper()):
                continue
            tok |= tokens(row.get("partner_a") or "")
            if not (row.get("partner_b_band") or "").strip():
                tok |= tokens(row.get("partner_b") or "")
    return tok


def report(title: str, items) -> None:
    items = sorted(items)
    if items:
        print(f"\n{title} ({len(items)}):")
        print("  " + ", ".join(items))


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panel", required=True,
                    help="Panel name, matching the assets/<PANEL>_panel_* prefix.")
    ap.add_argument("--assets", type=Path, default=Path("assets"))
    ap.add_argument("--dictionary", action="store_true",
                    help="Also check that every gene the fusion dictionary "
                         "names for this panel is actually on it.")
    ap.add_argument("--coverage-tolerance", type=float, default=0.30,
                    help="Relative per-chromosome base difference between the "
                         "T2T and hg38 BEDs above which a chromosome is "
                         "flagged [0.30]. Coordinates differ between "
                         "references, so exact agreement is not expected. "
                         "Where T2T covers less than hg38, the shortfall is "
                         "sequencing that did not happen.")
    ap.add_argument("--strict", action="store_true",
                    help="Exit non-zero on any mismatch. Without it, only a "
                         "missing or empty BED is an error.")
    args = ap.parse_args()

    a, p = args.assets, args.panel
    paths = {
        "targets": a / f"{p}_panel_targets.tsv",
        "t2t_chr": a / f"{p}_panel_t2t_chr.bed",
        "t2t_NC":  a / f"{p}_panel_t2t_NC.bed",
        "hg38":    a / f"{p}_panel_hg38.bed",
    }

    tgt_tok, tgt_n = read_targets(paths["targets"])
    chr_tok, chr_n, chr_b, chr_pc = read_bed(paths["t2t_chr"])
    nc_tok,  nc_n,  nc_b, _nc_pc = read_bed(paths["t2t_NC"])
    h_tok,   h_n,   h_b, h_pc = read_bed(paths["hg38"])

    print(f"{p} panel")
    print(f"  design table {paths['targets'].name:<30} {tgt_n:>4} targets")
    print(f"  T2T chr      {paths['t2t_chr'].name:<30} {chr_n:>4} regions  "
          f"{chr_b / 1e6:6.2f} Mb")
    print(f"  T2T NC_      {paths['t2t_NC'].name:<30} {nc_n:>4} regions  "
          f"{nc_b / 1e6:6.2f} Mb")
    print(f"  hg38         {paths['hg38'].name:<30} {h_n:>4} regions  "
          f"{h_b / 1e6:6.2f} Mb")

    errors, warnings = [], []
    counts = {"t2t_chr": chr_n, "t2t_NC": nc_n, "hg38": h_n}

    for key in ("t2t_chr", "t2t_NC", "hg38"):
        if not paths[key].exists():
            errors.append(f"{paths[key].name} does not exist")
        elif counts[key] == 0:
            errors.append(
                f"{paths[key].name} has no intervals. If this is the shipped "
                f"placeholder, replace it: ClairS-TO would call nothing and "
                f"the SNV report would be empty.")

    if chr_n and nc_n:
        if chr_tok != nc_tok:
            warnings.append("T2T chr- and NC_-named BEDs disagree on genes")
            report("In chr but not NC_", chr_tok - nc_tok)
            report("In NC_ but not chr", nc_tok - chr_tok)
        if chr_b != nc_b:
            warnings.append(
                f"T2T chr and NC_ BEDs cover different base counts "
                f"({chr_b:,} vs {nc_b:,}); they should be the same intervals "
                f"under two naming conventions")

    if chr_n and h_n:
        only_t2t = chr_tok - h_tok
        only_hg38 = h_tok - chr_tok
        # Reported worst-first: an hg38-only gene means data that was never
        # acquired, which no reanalysis recovers.
        if only_hg38:
            warnings.append(
                "NOT SEQUENCED: genes on hg38 but not T2T. Adaptive sampling "
                "runs against T2T, so these were never enriched. Not "
                "recoverable without re-sequencing.")
            report("On hg38 but not T2T - NOT enriched during sequencing; "
                   "only off-target depth exists, and downstream callers will "
                   "run over the region and find almost nothing",
                   only_hg38)
        if only_t2t:
            warnings.append(
                "captured but not analysed: genes on T2T but not hg38. "
                "Recoverable by rebuilding the hg38 BED and re-running the "
                "hg38 track over existing BAMs.")
            report("On T2T but not hg38 - sequenced at on-target depth, then "
                   "excluded from the SNV calling region",
                   only_t2t)

        # T2T listed first: it is the BED the instrument enriches against, so
        # it is the one that determines what was actually sequenced.
        drift = compare_chrom_coverage(chr_pc, h_pc, "T2T", "hg38",
                                       args.coverage_tolerance)
        if drift:
            warnings.append("per-chromosome coverage differs between "
                            "references beyond tolerance")
            print(f"\nCoverage differs by more than "
                  f"{args.coverage_tolerance:.0%} on ({len(drift)}):")
            for d in drift:
                print(f"  {d}")

    if tgt_n:
        if chr_n and (missing := tgt_tok - chr_tok):
            warnings.append("design targets absent from the T2T BED")
            report("In the design table but not the T2T BED", missing)
        if h_n and (missing := tgt_tok - h_tok):
            warnings.append("design targets absent from the hg38 BED")
            report("In the design table but not the hg38 BED", missing)

    if args.dictionary:
        dict_tok = read_dictionary(a / "al_fusion_dictionary.tsv", p)
        if dict_tok and chr_n and (orphan := dict_tok - chr_tok):
            warnings.append("dictionary genes absent from the panel")
            report("Named by the fusion dictionary but not on this panel "
                   "(these pairs can never be called here)", orphan)

    print()
    for e in errors:
        print(f"ERROR: {e}")
    for w in warnings:
        print(f"WARNING: {w}")
    if not errors and not warnings:
        print("All descriptions of this panel agree.")

    if errors:
        return 1
    return 1 if (warnings and args.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
'''

NEW_CHECKER = r'''#!/usr/bin/env python3
"""
check_panel_consistency.py
==========================

Cross-checks the descriptions of a panel against each other, and the fusion
tables against the panel, and reports the mismatches that would otherwise
fail silently.

WHY
---
A panel is described in several places, each consumed by a different part of
the pipeline:

  the design table (legacy)    what was intended
  the T2T BED, chr-named       fusion calling, on-target QC, intragenic
                               duplication
  the T2T BED, NC_-named       the MinKNOW adaptive-sampling configuration
  the hg38 BED                 ClairS-TO calling region, ichorCNA mask, the
                               SNV panel filter, tandem duplication
  the per-gene BED             names the gene at a breakpoint

Nothing in the pipeline compares them, and the two failure directions are not
symmetric, because adaptive sampling on the P2i runs against T2T.

The NC_-named T2T BED is the contract with the instrument: it decides whether
reads exist at all. Reads falling outside it are ejected mid-strand, leaving
only off-target depth. The hg38 BED is downstream and decides only whether
data that already exists gets analysed. So:

  on T2T, not on hg38   sequenced at full on-target depth, then excluded from
                        the calling region. Recoverable: rebuild the hg38 BED
                        and re-run the hg38 track over the existing BAMs.

  on hg38, not on T2T   never enriched. Downstream callers are pointed at the
                        region and find close to nothing. NOT recoverable
                        without re-sequencing.

The fusion tables fail in the same quiet way. A dictionary row whose partner
is not on the panel can never be named; an anchor that is not on the panel
never fires; a row whose two partners sit in one merged interval, without a
minimum span, names every small deletion in that interval. None of these is
logged, and the first two look like a negative result.

Entirely data-driven: it reads whatever files it is given and holds no gene
list of its own.

WHAT IS CHECKED
---------------
Each finding has a check name and an item, which is what an exception names.

Files
  bed_missing                 a BED does not exist            (never accepted)
  bed_empty                   a BED has no intervals          (never accepted)
  chr_nc_differ               the chr- and NC_-named T2T BEDs are not the
                              same intervals with the same labels
  not_sequenced               named on hg38 but not on T2T    item: the name
  not_analysed                named on T2T but not on hg38    item: the name
  coverage_drift              covered bases per chromosome differ between
                              the references beyond tolerance item: the contig
  design_target_absent_t2t    in the design table, not on the T2T BED
  design_target_absent_hg38   in the design table, not on the hg38 BED

Per-gene BED (--gene-model, --hg38-gene-model)
  gene_model_duplicate        a name occurs on more than one feature
  gene_outside_interval       a feature does not lie inside exactly one
                              interval of the merged BED
  gene_not_named_by_interval  the interval holding a feature does not name it
  label_constituent_unknown   a constituent of a comma-joined interval label
                              is not the name of a feature. The annotator
                              looks each constituent up by that exact name.
  The hg38 pair is checked in the same way; its items carry the prefix hg38:.

Fusion tables, rows in the panel's disease scope (--disease-scope)
  dictionary_not_callable     partner_a is not on the panel, or partner_b is
                              not and the row gives no partner_b_band: the
                              pair can never be named     item: A::B (disease)
  dictionary_no_min_span      both partners lie in one merged interval and
                              the row has no min_span_bp   item: A::B (disease)
  dictionary_duplicate_pair   the same pair is listed twice in scope; which
                              row names a junction is then an accident of
                              file order                   item: A::B
  anchor_duplicate            an anchor is listed twice in scope
  anchor_off_panel            an anchor names nothing on the panel
  lesion_gene_unknown         a lesion target is neither a feature of the
                              per-gene BED nor named on the panel

ACCEPTED EXCEPTIONS
-------------------
--exceptions names a table with the columns panel, check, item, reason. A
finding whose panel, check and item match a row is reported as accepted,
with that row's reason, and does not fail the check. bed_missing and
bed_empty cannot be accepted. An exception that matches no finding is itself
a finding (exception_unused), so the table cannot outlive what it excuses.

EXIT STATUS
-----------
  1   a BED is missing or empty
  1   with --strict, any finding that is not accepted
  0   otherwise

Usage:
  The pipeline's form, every file named:
    check_panel_consistency.py --panel AL_v2 --disease-scope ANY \\
        --t2t-chr assets/aWGS_AL_v2_t2t_chr.bed \\
        --t2t-nc assets/aWGS_AL_v2_t2t_NC_forMaskedY.bed \\
        --hg38 assets/aWGS_AL_v2_hg38_chr.bed \\
        --gene-model assets/aWGS_AL_v2_t2t_genes_chr.bed \\
        --hg38-gene-model assets/aWGS_AL_v2_hg38_genes_chr.bed \\
        --dictionary-table assets/al_fusion_dictionary.tsv \\
        --anchors assets/al_fusion_anchors.tsv \\
        --lesion-targets assets/al_lesion_targets.tsv \\
        --exceptions assets/panel_consistency_exceptions.tsv \\
        --strict --out AL_v2.panel_consistency.tsv

  The legacy form, files found by the assets/<PANEL>_panel_* naming:
    check_panel_consistency.py --panel AML --dictionary
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

# Shared reading of panel labels; lives beside this script in bin/.
import panel_labels

__version__ = "0.2.0"

# Label components that are not gene symbols. Compound labels arise where
# regions merged during panel construction ('TAL1/STIL' on the legacy
# panels, 'TAL1,STIL' on aWGS_AL_v2), so labels are tokenised rather than
# compared as strings.
SUFFIX = set(panel_labels.SUFFIX_TOKENS)

DISEASE_SCOPES = ("AML", "ALL", "ANY")

# Findings no exception can excuse: without the BED there is no panel.
NEVER_ACCEPTED = ("bed_missing", "bed_empty")

REPORT_COLUMNS = ["panel", "check", "item", "status", "detail", "reason"]


def tokens(label: str) -> set:
    return set(panel_labels.norm_tokens(label))


def in_scope(disease: str, scope: str) -> bool:
    """Whether a table row marked `disease` applies under `scope`.

    The same rule as the annotator's: a scope of AML or ALL keeps that
    disease's rows and the BOTH rows; ANY keeps every row.
    """
    return scope == "ANY" or disease in ("BOTH", scope)


def read_intervals(path):
    """Rows of a BED as (chrom, start, end, label), in file order."""
    out = []
    if path is None or not Path(path).exists():
        return out
    for line in Path(path).read_text().splitlines():
        if not line.strip() or line.startswith(("#", "track")):
            continue
        f = line.split("\t")
        if len(f) < 4:
            continue
        out.append((f[0], int(f[1]), int(f[2]), f[3].strip()))
    return out


def read_bed(path: Path):
    """Return (gene tokens, region count, total bases, bases per chromosome).

    Per-chromosome totals matter because token comparison alone cannot see a
    partial coverage difference: a region can carry the right gene label on
    both references while spanning a much smaller interval on one of them.
    """
    tok, n, bases = set(), 0, 0
    per_chrom: dict = {}
    for chrom, start, end, label in read_intervals(path):
        n += 1
        width = end - start
        bases += width
        per_chrom[chrom] = per_chrom.get(chrom, 0) + width
        tok |= tokens(label)
    return tok, n, bases, per_chrom


def compare_chrom_coverage(a: dict, b: dict, label_a: str, label_b: str,
                           tolerance: float):
    """Chromosomes whose covered bases differ by more than `tolerance`.

    Coordinates differ between references, so exact agreement is not expected;
    a large relative difference means the two BEDs are describing different
    designs rather than the same design in different coordinates.

    Returns (chromosome, description) pairs.
    """
    out = []
    for chrom in sorted(set(a) | set(b), key=lambda c: (len(c), c)):
        va, vb = a.get(chrom, 0), b.get(chrom, 0)
        ref = max(va, vb)
        if ref == 0:
            continue
        if abs(va - vb) / ref > tolerance:
            out.append((chrom,
                        f"{label_a} {va:,} bp vs {label_b} {vb:,} bp"))
    return out


def read_targets(path):
    tok, n = set(), 0
    if path is None or not Path(path).exists():
        return tok, n
    with open(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if (row.get("KEEP") or "").strip().upper() != "Y":
                continue
            n += 1
            tok |= tokens(row.get("GENE_OR_REGION") or "")
    return tok, n


def read_table(path):
    """Rows of a tab-separated table whose header may follow '#' comments."""
    if path is None or not Path(path).exists():
        return []
    lines = [l for l in Path(path).read_text().splitlines()
             if l.strip() and not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def scoped(rows, scope):
    return [r for r in rows
            if in_scope((r.get("disease") or "BOTH").strip().upper(), scope)]


def pair_item(row) -> str:
    return (f"{(row.get('partner_a') or '').strip()}::"
            f"{(row.get('partner_b') or '').strip()} "
            f"({(row.get('disease') or 'BOTH').strip()})")


class Findings:
    """Collects findings and settles each against the accepted exceptions."""

    def __init__(self, panel, exceptions):
        self.panel = panel
        # (check, item) -> reason, for this panel's rows only.
        self.exceptions = exceptions
        self.used = set()
        self.rows = []

    def add(self, check, item, detail):
        key = (check, item)
        reason = self.exceptions.get(key)
        if reason is not None and check not in NEVER_ACCEPTED:
            self.used.add(key)
            status = "accepted"
        else:
            status, reason = "open", ""
        self.rows.append({"panel": self.panel, "check": check, "item": item,
                          "status": status, "detail": detail,
                          "reason": reason})

    def close(self):
        """An exception that excused nothing is a finding of its own."""
        for (check, item), reason in sorted(self.exceptions.items()):
            if (check, item) not in self.used:
                self.rows.append({
                    "panel": self.panel, "check": "exception_unused",
                    "item": f"{check}: {item}", "status": "open",
                    "detail": "listed in the exceptions table but no such "
                              "finding was raised; remove the row",
                    "reason": reason})

    def open(self):
        return [r for r in self.rows if r["status"] == "open"]

    def accepted(self):
        return [r for r in self.rows if r["status"] == "accepted"]


def read_exceptions(path, panel):
    out = {}
    if path is None:
        return out
    if not Path(path).exists():
        sys.stderr.write(f"ERROR: exceptions table not found: {path}\n")
        sys.exit(1)
    for row in read_table(path):
        if (row.get("panel") or "").strip() != panel:
            continue
        check = (row.get("check") or "").strip()
        item = (row.get("item") or "").strip()
        reason = (row.get("reason") or "").strip()
        if not check or not item:
            continue
        if not reason:
            sys.stderr.write(
                f"ERROR: {path}: the exception for {panel} / {check} / "
                f"{item} gives no reason\n")
            sys.exit(1)
        out[(check, item)] = reason
    return out


def check_gene_model(found, merged, genes, prefix=""):
    """The per-gene BED against the merged BED of the same reference."""
    seen = {}
    for g in genes:
        seen[g[3]] = seen.get(g[3], 0) + 1
    for name, n in sorted(seen.items()):
        if n > 1:
            found.add("gene_model_duplicate", prefix + name,
                      f"{n} features carry this name; a lookup by name "
                      f"finds only one of them")

    by_chrom = {}
    for m in merged:
        by_chrom.setdefault(m[0], []).append(m)
    for chrom, start, end, name in genes:
        holders = [m for m in by_chrom.get(chrom, [])
                   if m[1] <= start and end <= m[2]]
        if len(holders) != 1:
            found.add("gene_outside_interval", prefix + name,
                      f"{chrom}:{start}-{end} lies inside {len(holders)} "
                      f"merged interval(s), not exactly one")
            continue
        if not (tokens(name) & tokens(holders[0][3])):
            found.add("gene_not_named_by_interval", prefix + name,
                      f"lies inside the interval labelled "
                      f"'{holders[0][3]}', which does not name it")

    names = set(seen)
    for _chrom, _start, _end, label in merged:
        if not panel_labels.is_compound(label):
            continue
        for part in panel_labels.split_compound(label):
            if part not in names:
                found.add("label_constituent_unknown", prefix + part,
                          f"constituent of the interval label '{label}' "
                          f"but not the name of a feature in the per-gene "
                          f"BED")


def check_fusion_tables(found, merged, gene_names, scope, dictionary,
                        anchors, lesions):
    panel_tok = set()
    interval_tok = []
    for m in merged:
        t = tokens(m[3])
        interval_tok.append(t)
        panel_tok |= t

    def intervals_naming(name):
        t = tokens(name)
        return {i for i, it in enumerate(interval_tok) if it & t}

    rows = scoped(dictionary, scope)
    pairs = {}
    for row in rows:
        a = (row.get("partner_a") or "").strip()
        b = (row.get("partner_b") or "").strip()
        if not a or not b:
            continue
        a_on = bool(tokens(a) & panel_tok)
        b_on = bool(tokens(b) & panel_tok)
        band = (row.get("partner_b_band") or "").strip()
        if not a_on or (not b_on and not band):
            missing = [n for n, on in ((a, a_on), (b, b_on)) if not on]
            found.add("dictionary_not_callable", pair_item(row),
                      f"{' and '.join(missing)} not on the panel"
                      + ("" if band else "; no partner_b_band")
                      + ": this pair can never be named here")
        if a_on and b_on and (intervals_naming(a) & intervals_naming(b)) \
                and not (row.get("min_span_bp") or "").strip():
            found.add("dictionary_no_min_span", pair_item(row),
                      "both partners lie in one merged interval and the "
                      "row has no min_span_bp: every deletion inside that "
                      "interval would take this name")
        pairs.setdefault(frozenset((a.upper(), b.upper())), []).append(row)
    for members in pairs.values():
        if len(members) > 1:
            first = members[0]
            found.add("dictionary_duplicate_pair",
                      f"{first['partner_a'].strip()}::"
                      f"{first['partner_b'].strip()}",
                      f"listed {len(members)} times in scope ("
                      + "; ".join(f"{(m.get('disease') or '').strip()}, "
                                  f"{(m.get('tier') or '').strip()}"
                                  for m in members)
                      + "): which row names a junction depends on file "
                        "order")

    seen = {}
    for row in scoped(anchors, scope):
        name = (row.get("anchor") or "").strip()
        if not name:
            continue
        seen[name] = seen.get(name, 0) + 1
        if seen[name] == 1 and not (tokens(name) & panel_tok):
            found.add("anchor_off_panel", name,
                      "names nothing on the panel: this anchor never fires")
    for name, n in sorted(seen.items()):
        if n > 1:
            found.add("anchor_duplicate", name,
                      f"listed {n} times in scope")

    for row in scoped(lesions, scope):
        gene = (row.get("gene") or "").strip()
        if not gene:
            continue
        if gene not in gene_names and not (tokens(gene) & panel_tok):
            found.add("lesion_gene_unknown", gene,
                      "neither a feature of the per-gene BED nor named on "
                      "the panel: this lesion is never reported")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panel", required=True,
                    help="Panel name. Labels the report, selects rows of the "
                         "exceptions table and, where the BEDs are not "
                         "named, the assets/<PANEL>_panel_* files.")
    ap.add_argument("--assets", type=Path, default=Path("assets"),
                    help="Where the legacy form looks for files [assets].")
    ap.add_argument("--t2t-chr", type=Path, help="Merged T2T BED, chr-named.")
    ap.add_argument("--t2t-nc", type=Path,
                    help="The same intervals, NC_-named: the MinKNOW target.")
    ap.add_argument("--hg38", type=Path, help="Merged hg38 BED.")
    ap.add_argument("--targets", type=Path,
                    help="Design table (legacy panels).")
    ap.add_argument("--gene-model", type=Path,
                    help="Per-gene T2T BED, one feature per entry.")
    ap.add_argument("--hg38-gene-model", type=Path,
                    help="Per-gene hg38 BED.")
    ap.add_argument("--disease-scope", choices=DISEASE_SCOPES,
                    help="Which rows of the fusion tables apply to this "
                         "panel. Default: the panel name when it is AML or "
                         "ALL; otherwise required with any fusion table.")
    ap.add_argument("--dictionary", action="store_true",
                    help="Legacy form: check assets/al_fusion_dictionary.tsv.")
    ap.add_argument("--dictionary-table", type=Path,
                    help="Fusion dictionary to check against the panel.")
    ap.add_argument("--anchors", type=Path, help="Anchor table.")
    ap.add_argument("--lesion-targets", type=Path, help="Lesion target table.")
    ap.add_argument("--exceptions", type=Path,
                    help="Accepted exceptions: panel, check, item, reason.")
    ap.add_argument("--coverage-tolerance", type=float, default=0.30,
                    help="Relative per-chromosome base difference between the "
                         "T2T and hg38 BEDs above which a chromosome is "
                         "flagged [0.30]. Coordinates differ between "
                         "references, so exact agreement is not expected. "
                         "Where T2T covers less than hg38, the shortfall is "
                         "sequencing that did not happen.")
    ap.add_argument("--strict", action="store_true",
                    help="Exit non-zero on any finding that is not accepted. "
                         "Without it, only a missing or empty BED is an "
                         "error.")
    ap.add_argument("--out", type=Path,
                    help="Write every finding, open and accepted, to this "
                         "table.")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    a, p = args.assets, args.panel
    paths = {
        "targets": args.targets or a / f"{p}_panel_targets.tsv",
        "t2t_chr": args.t2t_chr or a / f"{p}_panel_t2t_chr.bed",
        "t2t_NC":  args.t2t_nc or a / f"{p}_panel_t2t_NC.bed",
        "hg38":    args.hg38 or a / f"{p}_panel_hg38.bed",
    }
    dictionary_path = args.dictionary_table or (
        a / "al_fusion_dictionary.tsv" if args.dictionary else None)
    scope = args.disease_scope or (p.upper() if p.upper() in ("AML", "ALL")
                                   else None)
    if scope is None and (dictionary_path or args.anchors
                          or args.lesion_targets):
        ap.error("--disease-scope is required to check the fusion tables of "
                 "a panel not named AML or ALL")

    found = Findings(p, read_exceptions(args.exceptions, p))

    tgt_tok, tgt_n = read_targets(paths["targets"])
    chr_tok, chr_n, chr_b, chr_pc = read_bed(paths["t2t_chr"])
    nc_tok,  nc_n,  nc_b, _nc_pc = read_bed(paths["t2t_NC"])
    h_tok,   h_n,   h_b, h_pc = read_bed(paths["hg38"])
    merged = read_intervals(paths["t2t_chr"])
    merged_h = read_intervals(paths["hg38"])
    genes = read_intervals(args.gene_model)
    genes_h = read_intervals(args.hg38_gene_model)

    print(f"{p} panel" + (f" (disease scope {scope})" if scope else ""))
    if tgt_n:
        print(f"  design table {paths['targets'].name:<40} {tgt_n:>4} targets")
    print(f"  T2T chr      {paths['t2t_chr'].name:<40} {chr_n:>4} regions  "
          f"{chr_b / 1e6:6.2f} Mb")
    print(f"  T2T NC_      {paths['t2t_NC'].name:<40} {nc_n:>4} regions  "
          f"{nc_b / 1e6:6.2f} Mb")
    print(f"  hg38         {paths['hg38'].name:<40} {h_n:>4} regions  "
          f"{h_b / 1e6:6.2f} Mb")
    if args.gene_model:
        print(f"  T2T genes    {args.gene_model.name:<40} {len(genes):>4} features")
    if args.hg38_gene_model:
        print(f"  hg38 genes   {args.hg38_gene_model.name:<40} {len(genes_h):>4} features")

    counts = {"t2t_chr": chr_n, "t2t_NC": nc_n, "hg38": h_n}
    for key in ("t2t_chr", "t2t_NC", "hg38"):
        if not paths[key].exists():
            found.add("bed_missing", paths[key].name, "does not exist")
        elif counts[key] == 0:
            found.add("bed_empty", paths[key].name,
                      "has no intervals. If this is the shipped placeholder, "
                      "replace it: ClairS-TO would call nothing and the SNV "
                      "report would be empty.")
    for label, path in (("--gene-model", args.gene_model),
                        ("--hg38-gene-model", args.hg38_gene_model)):
        if path is not None and not read_intervals(path):
            found.add("bed_missing" if not path.exists() else "bed_empty",
                      path.name, f"given as {label}")

    if chr_n and nc_n:
        # The same intervals under two contig namings: start, end and label
        # must agree row for row. Contig names are not compared.
        same = ([(s, e, lab) for _c, s, e, lab in merged]
                == [(s, e, lab) for _c, s, e, lab in
                    read_intervals(paths["t2t_NC"])])
        if not same:
            found.add("chr_nc_differ", paths["t2t_NC"].name,
                      f"not the same intervals and labels as "
                      f"{paths['t2t_chr'].name} ({chr_n} regions, {chr_b:,} "
                      f"bp vs {nc_n} regions, {nc_b:,} bp); they should be "
                      f"one set of intervals under two naming conventions")

    if chr_n and h_n:
        # Where a per-gene BED exists for both references the entries are
        # compared by their exact names. Otherwise by gene token, since a
        # merged label need not be spelled alike on the two references.
        if genes and genes_h:
            t2t_names = {g[3] for g in genes}
            hg38_names = {g[3] for g in genes_h}
        else:
            t2t_names, hg38_names = chr_tok, h_tok
        # Worst first: an hg38-only entry is data that was never acquired,
        # which no reanalysis recovers.
        for name in sorted(hg38_names - t2t_names):
            found.add("not_sequenced", name,
                      "on hg38 but not T2T. Adaptive sampling runs against "
                      "T2T, so this was never enriched; downstream callers "
                      "run over the region and find almost nothing. Not "
                      "recoverable without re-sequencing.")
        for name in sorted(t2t_names - hg38_names):
            found.add("not_analysed", name,
                      "on T2T but not hg38: sequenced at on-target depth, "
                      "then outside the hg38 calling region")
        # T2T listed first: it is the BED the instrument enriches against, so
        # it is the one that determines what was actually sequenced.
        for chrom, text in compare_chrom_coverage(
                chr_pc, h_pc, "T2T", "hg38", args.coverage_tolerance):
            found.add("coverage_drift", chrom,
                      f"{text}: differs by more than "
                      f"{args.coverage_tolerance:.0%} between references")

    if tgt_n:
        if chr_n:
            for name in sorted(tgt_tok - chr_tok):
                found.add("design_target_absent_t2t", name,
                          "in the design table but not the T2T BED")
        if h_n:
            for name in sorted(tgt_tok - h_tok):
                found.add("design_target_absent_hg38", name,
                          "in the design table but not the hg38 BED")

    if genes and merged:
        check_gene_model(found, merged, genes)
    if genes_h and merged_h:
        check_gene_model(found, merged_h, genes_h, prefix="hg38:")

    if merged and (dictionary_path or args.anchors or args.lesion_targets):
        for path in (dictionary_path, args.anchors, args.lesion_targets):
            if path is not None and not Path(path).exists():
                sys.stderr.write(f"ERROR: table not found: {path}\n")
                return 1
        check_fusion_tables(found, merged, {g[3] for g in genes}, scope,
                            read_table(dictionary_path),
                            read_table(args.anchors),
                            read_table(args.lesion_targets))

    found.close()

    def show(rows, heading):
        if not rows:
            return
        print(f"\n{heading} ({len(rows)}):")
        by_check = {}
        for r in rows:
            by_check.setdefault(r["check"], []).append(r)
        for check, members in by_check.items():
            print(f"  {check} ({len(members)})")
            for r in members:
                tail = f"  [{r['reason']}]" if r["status"] == "accepted" else ""
                print(f"    {r['item']}: {r['detail']}{tail}")

    show(found.accepted(), "Accepted exceptions")
    show(found.open(), "FINDINGS")

    if args.out:
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=REPORT_COLUMNS, delimiter="\t",
                               lineterminator="\n")
            w.writeheader()
            w.writerows(found.rows)

    fatal = [r for r in found.open() if r["check"] in NEVER_ACCEPTED]
    print()
    if not found.rows:
        print("All descriptions of this panel agree.")
    else:
        print(f"{len(found.open())} open finding(s), "
              f"{len(found.accepted())} accepted exception(s).")
    for r in fatal:
        print(f"ERROR: {r['item']}: {r['detail']}")

    if fatal:
        return 1
    return 1 if (found.open() and args.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
'''

EDITS = {
    "bin/check_panel_consistency.py": [(OLD_CHECKER, NEW_CHECKER)],
    "nextflow.config": NEXTFLOW_CONFIG,
    "workflows/al_awgs.nf": WORKFLOW,
    "conf/modules.config": MODULES_CONFIG,
    "conf/envs.config": ENVS_CONFIG,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "panel_consistency_gate_v1",
                          ".panelgate.bak", EDITS))
