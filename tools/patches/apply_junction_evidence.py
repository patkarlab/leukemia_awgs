#!/usr/bin/env python3
"""
apply_junction_evidence.py

A support floor for aWGS_AL_v2: 3 distinct molecules and 2 callers.

Why
---
An anchor makes every junction that touches it reportable. On aWGS_AL_v2
that is 18 to 44 junctions per patient after the derived exclusion list,
nearly all of them two reads from one caller. The laboratory set a floor on
21 Dec 2026 and said which junctions it applies to:

  * a junction reported only through an anchor: always;
  * a junction the dictionary names: only when a breakend lies further
    than 100 kb from the gene the name rests on and outside that gene's
    anchor window, or when the partner was matched by band;
  * a lesion-table deletion: never.

The values are rows of assets/al_evidence_rules.tsv. A junction below the
floor stays in the table, listed and not reportable.

Change
------
  bin/annotate_al_fusions.py  (0.7.0 -> 0.8.0)
      --evidence-rules and --anchor-windows. With the rules, every
      reportable row gets "floor" (applies or exempt) and "floor_basis",
      which states the distance where a named junction is not exempt. The
      windows are used for the exemption only; the anchor rule is still
      the gene body. Without the rules both columns are empty.
  modules/local/junction_evidence.nf  (new, not patched here)
      JUNCTION_EVIDENCE after AUGMENT_SV_SUPPORT: molecules from the T2T
      BAM (bin/count_junction_molecules.py), then the floor
      (bin/apply_evidence_floor.py). A panel without rules is passed
      through byte for byte.
  subworkflows/local/t2t_track.nf
      The panel's rules and windows reach the annotator; JUNCTION_EVIDENCE
      sits between AUGMENT_SV_SUPPORT and MERGE_TRANSLOCATIONS and its
      table is the one the IGV page and the report read.
  modules/local/annotate_al_fusions.nf
      Two more optional elements in the per-sample tuple.
  conf/panels.config
      Key evidence_rules in the AL_v2 block, with its checksum.
  conf/modules.config, conf/envs.config
      JUNCTION_EVIDENCE publishes <id>.leukemia_annotated.tsv where
      AUGMENT_SV_SUPPORT did; the latter no longer publishes.
  bin/igv_snapshots.py
      support_molecules and evidence are shown beside each junction.
  tests/regression/replay_annotations.py
      --evidence applies the floor on AL_v2. A stored analysis has no
      alignments, so the callers' largest read count stands in for
      molecules and the evidence text says so.

Usage
-----
    python3 tools/patches/apply_junction_evidence.py --check
    python3 tools/patches/apply_junction_evidence.py
    python3 tools/patches/apply_junction_evidence.py --revert

Backup: <file>.evidence.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

ANNOTATOR = [
    ('__version__ = "0.7.0"', '__version__ = "0.8.0"'),
    ('''import panel_labels
''',
     '''import panel_labels
import evidence_rules
'''),
    ('''def annotate(records, panel, dictionary, anchors, sample, cytobands, panel_name,
             gene_model=None, lesion_targets=None):
''',
     '''# -----------------------------------------------------------------------------
# The support floor: which rows it applies to
# -----------------------------------------------------------------------------
def load_anchor_windows(path):
    """[(tokens, anchor, chrom, window_start, window_end)] from the panel's
    anchor windows file (bin/derive_anchor_windows.py)."""
    out = []
    if path is None:
        return out
    with open(path) as fh:
        for row in csv.DictReader((l for l in fh if not l.startswith("#")),
                                  delimiter="\\t"):
            start, end = int(row["gene_start"]), int(row["gene_end"])
            out.append((norm_tokens(row["anchor"]), row["anchor"],
                        row["chrom"], start - int(row["window_left_bp"]),
                        end + int(row["window_right_bp"])))
    return out


def _named_side(chrom, pos, label, partner_tok, model, windows, limit):
    """(exempt, why not) for one breakend of a named junction.

    The breakend is measured against the gene the name rests on: the
    gene-model features that carry a token shared by this side's label and
    the dictionary partner. It is exempt inside that gene, within `limit`
    of it, or inside that gene's anchor window."""
    matched = norm_tokens(label) & partner_tok
    dists = []
    for g in model or ():
        if g.chrom == chrom and norm_tokens(g.name) & matched:
            dists.append((max(g.start - pos, pos - g.end, 0), g.name))
    if not dists:
        return False, "distance to the named gene not measured"
    dist, name = min(dists)
    if dist <= limit:
        return True, ""
    for tok, _anchor, w_chrom, w_start, w_end in windows or ():
        if w_chrom == chrom and w_start <= pos <= w_end and tok & matched:
            return True, ""
    return False, f"{name} {dist} bp from the breakend"


def floor_decision(record, row, quality, lesion, dictionary, label_a,
                   label_b, model, windows, rules):
    """("applies" | "exempt", basis) for a reportable row.

    `row` and `quality` are what the dictionary lookup returned, before
    the type check renamed the quality: a name given through a band is a
    band match whatever the type of the call. (Laboratory, 21 Dec 2026.)"""
    if lesion:
        return "exempt", "lesion-table deletion"
    if row is None:
        return "applies", "anchor only"
    if quality != "full":
        return "applies", "named; " + BAND_FLAG
    entry = next((e for e in dictionary if e.row is row), None)
    if entry is None:
        return "applies", "named; dictionary row not found"
    ta, tb = norm_tokens(label_a), norm_tokens(label_b)
    limit = rules["named_gene_distance_bp"]
    # Which breakend belongs to which partner. Two breakends in the flank
    # of one merged interval both carry both names (PAR1: the label is
    # "CRLF2,P2RY8,CSF2RA" on either side), so both assignments are tried
    # and the junction is exempt when either fits.
    tried = []
    for tok_a, tok_b in ((entry.tok_a, entry.tok_b),
                         (entry.tok_b, entry.tok_a)):
        if not (ta & tok_a and tb & tok_b):
            continue
        far = []
        for chrom, pos, label, tok in (
                (record.chrom, record.pos, label_a, tok_a),
                (record.mate_chrom, record.mate_pos, label_b, tok_b)):
            if chrom is None or pos is None:
                far.append("breakend without a position")
                continue
            ok, why = _named_side(chrom, pos, label, tok, model, windows,
                                  limit)
            if not ok:
                far.append(why)
        if not far:
            return "exempt", (f"named; each breakend in the named gene, "
                              f"within {limit} bp of it or in its anchor "
                              f"window")
        tried.append(far)
    if not tried:
        return "applies", "named; partners not placed on the breakends"

    def worst(far):
        found = [int(m) for m in re.findall(r" (\d+) bp from", " ".join(far))]
        return (len(far), max(found) if found else 0)

    far = min(tried, key=worst)
    return "applies", f"named; {'; '.join(far)} (limit {limit} bp)"


def annotate(records, panel, dictionary, anchors, sample, cytobands, panel_name,
             gene_model=None, lesion_targets=None, windows=None, rules=None):
'''),
    ('''        if hit:
            _why = type_contradiction(r, hit.get("name", ""))
''',
     '''        lookup_row, lookup_quality = hit, quality
        if hit:
            _why = type_contradiction(r, hit.get("name", ""))
'''),
    ('''        reportable = "yes" if (hit or hits or les) else "no"
''',
     '''        reportable = "yes" if (hit or hits or les) else "no"

        # The support floor is a rule of the panel (its evidence_rules).
        # Whether it applies to this row is decided here, where the gene
        # model and the anchor windows are; counting and applying is
        # JUNCTION_EVIDENCE's.
        floor, floor_basis = "", ""
        if rules is not None and reportable == "yes":
            floor, floor_basis = floor_decision(
                r, lookup_row, lookup_quality, les, dictionary, gene_a,
                gene_b, gene_model, windows, rules)
'''),
    ('''            "reportable":      reportable,
''',
     '''            "reportable":      reportable,
            "floor":           floor,
            "floor_basis":     floor_basis,
'''),
    ('''    "anchor", "anchor_class", "reportable", "dict_notes",
''',
     '''    "anchor", "anchor_class", "reportable", "floor", "floor_basis",
    "dict_notes",
'''),
    ('''    ap.add_argument("--excluded-tol", type=int, default=50,
''',
     '''    ap.add_argument("--evidence-rules", type=Path, default=None,
                    help="The panel's support floor (al_evidence_rules.tsv). "
                         "With it, each reportable row says whether the "
                         "floor applies to it. Without it there is no floor.")
    ap.add_argument("--anchor-windows", type=Path, default=None,
                    help="The panel's anchor windows. A named junction with "
                         "a breakend in the window of its named gene is "
                         "exempt from the floor.")
    ap.add_argument("--excluded-tol", type=int, default=50,
'''),
    ('''    rows = annotate(records, panel, dictionary, anchors, args.sample,
                    cytobands, args.panel, gene_model, lesion_targets)
''',
     '''    rules = None
    if args.evidence_rules is not None:
        try:
            rules = evidence_rules.load(args.evidence_rules)
        except evidence_rules.RulesError as exc:
            sys.stderr.write(f"ERROR: {exc}\\n")
            return 1
    windows = load_anchor_windows(args.anchor_windows)
    if rules is not None:
        sys.stderr.write(
            f"support floor: {rules['min_molecules']} molecules and "
            f"{rules['min_callers']} callers; a named junction is exempt "
            f"within {rules['named_gene_distance_bp']} bp of its genes; "
            f"{len(windows)} anchor window(s)\\n")

    rows = annotate(records, panel, dictionary, anchors, args.sample,
                    cytobands, args.panel, gene_model, lesion_targets,
                    windows=windows, rules=rules)
'''),
]

PANELS_CONFIG = [
    ('''            excluded_junctions_derived = "${projectDir}/assets/excluded_junctions.derived.tsv"
''',
     '''            excluded_junctions_derived = "${projectDir}/assets/excluded_junctions.derived.tsv"
            // The support floor: molecules and callers a junction needs,
            // and the distance within which a named junction is exempt.
            // A panel without this key has no floor.
            evidence_rules = "${projectDir}/assets/al_evidence_rules.tsv"
'''),
    ('''                anchor_windows  : '7bdbf15b',
''',
     '''                anchor_windows  : '7bdbf15b',
                evidence_rules  : '46bc0b0f',
'''),
]

MODULE = [
    ('''path(excluded_derived, stageAs: 'excluded_derived/*')
''',
     '''path(excluded_derived, stageAs: 'excluded_derived/*'), path(anchor_windows, stageAs: 'anchor_windows/*'), path(evidence_rules, stageAs: 'evidence_rules/*')
'''),
    ('''    def derived_arg = excluded_derived.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${excluded_derived}"
''',
     '''    def derived_arg = excluded_derived.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${excluded_derived}"
    // The panel's support floor and anchor windows; a panel without them
    // sends the placeholder and the annotator leaves the floor columns empty.
    def windows_arg = anchor_windows.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--anchor-windows ${anchor_windows}"
    def rules_arg   = evidence_rules.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--evidence-rules ${evidence_rules}"
'''),
    ('''        ${lesion_arg} \\\\
''',
     '''        ${lesion_arg} ${windows_arg} ${rules_arg} \\\\
'''),
]

T2T_TRACK = [
    ('''include { AUGMENT_SV_SUPPORT   } from '../../modules/local/augment_sv_support.nf'
''',
     '''include { AUGMENT_SV_SUPPORT   } from '../../modules/local/augment_sv_support.nf'
include { JUNCTION_EVIDENCE    } from '../../modules/local/junction_evidence.nf'
'''),
    ('''                          file(params.panels[meta.panel].excluded_junctions_derived
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))
''',
     '''                          file(params.panels[meta.panel].excluded_junctions_derived
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                          file(params.panels[meta.panel].anchor_windows
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true),
                          file(params.panels[meta.panel].evidence_rules
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))
'''),
    ('''            AUGMENT_SV_SUPPORT(ch_augment_in)
            MERGE_TRANSLOCATIONS(AUGMENT_SV_SUPPORT.out.annotated)
''',
     '''            AUGMENT_SV_SUPPORT(ch_augment_in)

            // Count the molecules behind each reportable junction from the
            // alignments and apply the panel's support floor. A panel
            // without evidence_rules is passed through unchanged.
            JUNCTION_EVIDENCE(
                AUGMENT_SV_SUPPORT.out.annotated
                    .join(t2t_bam_bai, by: 0)
                    .map { meta, table, bam, bai ->
                        tuple(meta, table, bam, bai,
                              file(params.panels[meta.panel].evidence_rules
                                       ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))
                    }
            )
            MERGE_TRANSLOCATIONS(JUNCTION_EVIDENCE.out.annotated)
'''),
    ('''Channel.empty() : AUGMENT_SV_SUPPORT.out.annotated
''',
     '''Channel.empty() : JUNCTION_EVIDENCE.out.annotated
'''),
]

MODULES_CONFIG = [
    ('''    withName: AUGMENT_SV_SUPPORT {
        publishDir = [ path: { "${params.outdir}/t2t/fusions" }, mode: 'copy', pattern: '*.tsv' ]
    }
''',
     '''    // An intermediate since JUNCTION_EVIDENCE: that process writes the
    // table under the same name, for every panel, and publishes it.
    withName: AUGMENT_SV_SUPPORT {
        publishDir = [ path: { "${params.outdir}/t2t/fusions" }, enabled: false ]
    }
    withName: JUNCTION_EVIDENCE {
        publishDir = [ path: { "${params.outdir}/t2t/fusions" }, mode: 'copy', pattern: '*.tsv' ]
    }
'''),
]

ENVS_CONFIG = [
    ('''    withName: AUGMENT_SV_SUPPORT   { conda = params.conda_awgs_sv }
''',
     '''    withName: AUGMENT_SV_SUPPORT   { conda = params.conda_awgs_sv }
    withName: JUNCTION_EVIDENCE    { conda = params.conda_awgs_sv }
'''),
]

IGV = [
    ('''    "strands",         # breakend orientation, from which the call type is read
''',
     '''    "strands",         # breakend orientation, from which the call type is read
    "support_molecules",  # distinct molecules at the junction, from the BAM
    "junction_callers",   # callers of every row of this junction
    "evidence",        # the support floor: exempt, at it, or below it
'''),
]

REPLAY = [
    ('''    "gene_a_source", "gene_b_source", "gene_a_dist", "gene_b_dist",
]
''',
     '''    "gene_a_source", "gene_b_source", "gene_a_dist", "gene_b_dist",
    "floor", "floor_basis", "junction_callers", "evidence",
]
'''),
    ('''    ap.add_argument("--excluded", action="store_true",
''',
     '''    ap.add_argument("--evidence", action="store_true",
                    help="apply the support floor on AL_v2, as the pipeline "
                         "does. A stored analysis has no alignments: the "
                         "callers' largest read count stands in for "
                         "molecules and the evidence column says so.")
    ap.add_argument("--excluded", action="store_true",
'''),
    ('''    excl_cache = {}
''',
     '''    floor_rules = floor_windows = None
    if args.evidence:
        sys.path.insert(0, str(REPO / "bin"))
        import apply_evidence_floor
        import count_junction_molecules
        import evidence_rules
        floor_rules = evidence_rules.load(args.assets / "al_evidence_rules.tsv")
        floor_windows = ann.load_anchor_windows(
            args.assets / "aWGS_AL_v2_anchor_windows.tsv")

    excl_cache = {}
'''),
    ('''            rows = ann.annotate(recs, panel, dic, anc, case, cyto, name, **kwargs)
''',
     '''            floored = args.evidence and name == "AL_v2"
            if floored:
                kwargs.update(windows=floor_windows, rules=floor_rules)
            rows = ann.annotate(recs, panel, dic, anc, case, cyto, name, **kwargs)
            if floored:
                tol = floor_rules["junction_tolerance_bp"]
                united = count_junction_molecules.unite_callers(rows, tol)
                reads = apply_evidence_floor.junction_reads(rows, tol)
                for r, callers, n in zip(rows, united, reads):
                    r["junction_callers"] = callers
                    r["junction_reads"] = str(n)
                    r["support_molecules"] = ""
                    r["evidence"], r["reportable"] = apply_evidence_floor.decide(
                        r, floor_rules, reads_as_molecules=True)
'''),
]

EDITS = {
    "bin/annotate_al_fusions.py": ANNOTATOR,
    "conf/panels.config": PANELS_CONFIG,
    "modules/local/annotate_al_fusions.nf": MODULE,
    "subworkflows/local/t2t_track.nf": T2T_TRACK,
    "conf/modules.config": MODULES_CONFIG,
    "conf/envs.config": ENVS_CONFIG,
    "bin/igv_snapshots.py": IGV,
    "tests/regression/replay_annotations.py": REPLAY,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "junction_evidence_v1", ".evidence.bak",
                          EDITS))
